# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Write and stream the ``blocks.symbolic`` archive member.

The member is written as valid JSON with exactly one compact record per line::

    {
    "12":{"uid":12,...},
    "13":{"uid":13,...}
    }

Any JSON reader can still decode it whole, which keeps older VeraGrid releases
compatible. The streaming reader does not depend on that layout: the C JSON
decoder finds the end of each record while decoding it, so indented tables
from older archives and single-line tables are read the same way. Line breaks
and the indentation after them are removed from each chunk as it is read, so
indented records are decoded once, at about the cost of compact ones. Records
are stored as read in a temporary file indexed by block UID.
"""

from __future__ import annotations

import json
import re
import shutil
import time
import zipfile
from collections.abc import Iterator, MutableMapping
from io import SEEK_END, TextIOWrapper
from tempfile import TemporaryFile
from typing import Any, BinaryIO, Dict

from VeraGridEngine.IO.veragrid.generic_io_functions import CustomJSONizer


class StoredBlockInfo:
    """Keep the record position and hierarchy independently of equations."""

    __slots__ = ("offset", "length", "children", "parameter_uids", "mapping_names")

    def __init__(self, offset: int, length: int, record: dict[str, Any]) -> None:
        """Index a record without retaining its expression dictionaries.

        :param offset: Record position in the temporary backing file.
        :param length: Encoded record length in bytes.
        :param record: Decoded block record.
        :return: None.
        """
        self.offset: int = offset
        self.length: int = length
        self.children: tuple[int, ...] = tuple(record.get("children", tuple()))
        # Malformed parameter containers are ignored, as the legacy migrations did.
        raw_parameters: Any = record.get("parameters", list())
        parameter_items: list[Any] = raw_parameters if isinstance(raw_parameters, list) else list()
        self.parameter_uids: frozenset[int] = frozenset(
            item["var"] for item in parameter_items
            if isinstance(item, dict) and isinstance(item.get("var", None), int))
        # Static mapping names let the legacy migrations decode only the records
        # they could change; None marks a malformed mapping container.
        raw_mapping: Any = record.get("api_obj_mapping", dict())
        self.mapping_names: frozenset[str] | None = (
            frozenset(raw_mapping) if isinstance(raw_mapping, dict) else None)


class SymbolicBlockStore(MutableMapping[int, dict[str, Any]]):
    """Own compact records on disk while the archive is being parsed."""

    __slots__ = ("_file", "_index")

    def __init__(self) -> None:
        """Create an automatically cleaned temporary record file.

        :return: None.
        """
        self._file: BinaryIO = TemporaryFile(mode="w+b")
        self._index: dict[int, StoredBlockInfo] = dict()

    def __getitem__(self, uid: int) -> dict[str, Any]:
        """Decode only the requested block.

        :param uid: Persisted block identity.
        :return: One independently decoded record.
        """
        info: StoredBlockInfo | None = self._index.get(uid, None)
        if info is None:
            raise KeyError(uid)
        else:
            self._file.seek(info.offset)
            encoded: bytes = self._file.read(info.length)
        record: dict[str, Any] = json.loads(encoded)
        return record

    def __setitem__(self, uid: int, record: dict[str, Any]) -> None:
        """Re-encode a record changed after reading (compatibility migrations).

        :param uid: Authoritative persisted block identity.
        :param record: Current record, including compatibility migrations.
        :return: None.
        """
        encoded: bytes = json.dumps(record, separators=(",", ":")).encode("utf-8")
        self.add_encoded(uid=uid, record=record, encoded=encoded)

    def __delitem__(self, uid: int) -> None:
        """Remove a record from the live index.

        :param uid: Persisted block identity.
        :return: None.
        """
        del self._index[uid]

    def __iter__(self) -> Iterator[int]:
        """Iterate persisted identities without decoding equations.

        :return: Iterator over the record index.
        """
        return iter(self._index)

    def __len__(self) -> int:
        """Return the number of indexed records.

        :return: Record count.
        """
        return len(self._index)

    def __contains__(self, uid: object) -> bool:
        """Check identity without reading the corresponding record.

        :param uid: Candidate persisted identity.
        :return: Whether the record exists.
        """
        return uid in self._index

    def add_encoded(self, uid: int, record: dict[str, Any], encoded: bytes) -> None:
        """Append the bytes a record was decoded from, without encoding it again.

        :param uid: Authoritative persisted block identity.
        :param record: Decoded record, used only to build the index entry.
        :param encoded: Valid JSON for exactly this record.
        :return: None.
        """
        self._file.seek(0, SEEK_END)
        offset: int = self._file.tell()
        self._file.write(encoded)
        self._index[uid] = StoredBlockInfo(offset, len(encoded), record)

    def get_info(self, uid: int) -> StoredBlockInfo | None:
        """Read ownership metadata without materializing a block record.

        :param uid: Persisted block identity.
        :return: Lightweight metadata, or None for an absent record.
        """
        info: StoredBlockInfo | None = self._index.get(uid, None)
        return info

    def get_child_uids(self) -> set[int]:
        """Collect every UID referenced as a child, without decoding records.

        Roots are the records that no other record lists as a child, so the
        parser uses this set to find them.

        :return: Child identities across the whole table.
        """
        child_uids: set[int] = set()
        info: StoredBlockInfo
        for info in self._index.values():
            child_uids.update(info.children)
        return child_uids

    def close(self) -> None:
        """Release backing storage after a failed or abandoned read.

        :return: None.
        """
        self._file.close()
        self._index.clear()


def _get_record_uid(record: Any) -> int:
    """Validate a decoded record and return its authoritative UID.

    :param record: Decoded JSON value.
    :return: Block UID.
    """
    uid: Any = record.get("uid", None) if isinstance(record, dict) else None
    if isinstance(uid, int) and not isinstance(uid, bool):
        return uid
    else:
        raise ValueError("Symbolic block records must be JSON objects with an integer uid")


class _BlockTableReader:
    """Decode one value at a time from a streamed JSON block table.

    ``json.JSONDecoder.raw_decode`` frames and decodes a complete JSON value in
    one pass of the C decoder, so record boundaries are never searched in
    Python. The reader only keeps a bounded text window: consumed text is
    dropped whenever more input is read.

    Line breaks and the indentation after them are removed from every chunk.
    JSON strings cannot contain a raw line break, so this only touches the
    whitespace between tokens, and tokens that need a separator always have
    a comma, colon or bracket between them. Removing it lets a huge indented
    record from an older archive fit in a buffer about ten times smaller,
    so it is retried and decoded far fewer times.
    """

    __slots__ = ("_stream", "_decoder", "_buffer", "_position", "_eof", "_chunk_size", "_line_indent")

    def __init__(self, stream: TextIOWrapper, chunk_size: int) -> None:
        """Prepare bounded text reads from one archive member.

        :param stream: Text view of the member.
        :param chunk_size: Characters requested per read.
        :return: None.
        """
        self._stream: TextIOWrapper = stream
        self._decoder: json.JSONDecoder = json.JSONDecoder()
        self._buffer: str = ""
        self._position: int = 0
        self._eof: bool = False
        self._chunk_size: int = chunk_size
        # A chunk may start in the middle of an indentation run; the spaces left
        # there are ordinary JSON whitespace.
        self._line_indent: re.Pattern[str] = re.compile(r"[\r\n]+[ \t]*")

    def _read_more(self) -> None:
        """Drop consumed text and append the next part of the member.

        A record that still does not decode after a read is retried with a read
        as large as the pending text, so the buffer doubles. This keeps the work
        linear when a corrupt member forces reading up to its end.

        :return: None.
        """
        # The target counts text after the indentation is removed; otherwise an
        # indented record would grow by a tenth of a read per retry and be
        # decoded hundreds of times.
        target: int = max(self._chunk_size, len(self._buffer) - self._position)
        parts: list[str] = list()
        added: int = 0
        while added < target and not self._eof:
            chunk: str = self._stream.read(self._chunk_size)
            if len(chunk) == 0:
                self._eof = True
            else:
                # Tables saved one record per line have no indentation, so the
                # whole-chunk regex scan is skipped for them.
                has_indent: bool = "\n " in chunk or "\n\t" in chunk
                stripped: str = self._line_indent.sub("", chunk) if has_indent else chunk
                parts.append(stripped)
                added += len(stripped)
        self._buffer = self._buffer[self._position:] + "".join(parts)
        self._position = 0

    def peek(self) -> str:
        """Find the next non-whitespace character without consuming it.

        :return: Next character, or an empty string at the end of the member.
        """
        found: bool = False
        while not found:
            # Whitespace between table entries is short (a newline and the
            # indentation), so a character loop costs little here.
            while self._position < len(self._buffer) and self._buffer[self._position] in " \t\r\n":
                self._position += 1
            if self._position < len(self._buffer) or self._eof:
                found = True
            else:
                self._read_more()
        if self._position < len(self._buffer):
            return self._buffer[self._position]
        else:
            return ""

    def consume(self, expected: str) -> None:
        """Consume required JSON punctuation.

        :param expected: Required character.
        :return: None.
        """
        if self.peek() == expected:
            self._position += 1
        else:
            raise ValueError("Invalid symbolic block table: expected " + expected)

    def decode_value(self) -> tuple[Any, str]:
        """Decode the next JSON value, reading more input while it is incomplete.

        A value cut by the end of the buffer and a corrupt value raise the same
        decoder error, so the reader keeps reading until the value decodes or
        the member ends. Keys and records are strings and objects, which only
        decode once their closing delimiter is present, so a cut value can
        never decode to a shorter one.

        :return: Decoded value and the exact text it was decoded from.
        """
        self.peek()
        value: Any = None
        end: int = -1
        while end < 0:
            try:
                value, end = self._decoder.raw_decode(self._buffer, self._position)
            except json.JSONDecodeError:
                if self._eof:
                    raise
                else:
                    self._read_more()
        text: str = self._buffer[self._position:end]
        self._position = end
        return value, text


def read_symbolic_block_store(source: BinaryIO, chunk_size: int = 1 << 22) -> SymbolicBlockStore:
    """Stream a persisted JSON block table into temporary disk storage.

    Any JSON layout is accepted: the one-record-per-line layout written by
    write_symbolic_block_table, the indented layout of older archives, and
    single-line JSON.

    :param source: Binary archive member, owned by this read operation.
    :param chunk_size: Characters requested per read.
    :return: Indexed records without a whole-member JSON buffer.
    """
    store: SymbolicBlockStore = SymbolicBlockStore()
    # newline="" keeps the text exactly as stored; "utf-8-sig" drops a BOM.
    text_stream: TextIOWrapper = TextIOWrapper(source, encoding="utf-8-sig", newline="")
    reader: _BlockTableReader = _BlockTableReader(stream=text_stream, chunk_size=chunk_size)
    try:
        reader.consume("{")
        closed: bool = reader.peek() == "}"
        while not closed:
            key: Any
            key_text: str
            key, key_text = reader.decode_value()
            if isinstance(key, str):
                reader.consume(":")
            else:
                raise ValueError("Symbolic block table keys must be strings")
            record: Any
            record_text: str
            record, record_text = reader.decode_value()
            uid: int = _get_record_uid(record)
            # The text is already free of line breaks, so it is stored as read.
            store.add_encoded(uid=uid, record=record, encoded=record_text.encode("utf-8"))
            # After a comma the next key is decoded; a trailing comma leaves "}"
            # there, which the decoder rejects.
            separator: str = reader.peek()
            if separator == ",":
                reader.consume(",")
            elif separator == "}":
                closed = True
            else:
                raise ValueError("Invalid symbolic block table separator")
        reader.consume("}")
        if reader.peek() != "":
            raise ValueError("Trailing data after symbolic block table")
        else:
            pass
    except Exception:
        store.close()
        raise
    finally:
        # The archive member belongs to the caller; do not close it with the wrapper.
        text_stream.detach()
    return store


def write_symbolic_block_table(f_zip_ptr: zipfile.ZipFile,
                               filename: str,
                               blocks: Dict[int, Dict[str, Any]]) -> None:
    """Write the block table with one compact record per line.

    Records are encoded into a temporary file first and copied into the archive
    only after all of them encoded, so an unserializable record leaves no
    partial member behind (the caller reports the TypeError and skips it). The
    whole table never exists as a single string.

    :param f_zip_ptr: Archive open for writing.
    :param filename: Member name.
    :param blocks: Block records keyed by UID.
    :return: None.
    """
    with TemporaryFile(mode="w+b") as encoded_table:
        encoded_table.write(b"{")
        first: bool = True
        uid: int
        for uid in blocks:
            if first:
                encoded_table.write(b"\n")
                first = False
            else:
                encoded_table.write(b",\n")
            # Keys are written the way json.dumps writes integer dictionary keys.
            line: str = (json.dumps(str(uid)) + ":"
                         + json.dumps(blocks[uid], separators=(",", ":"), cls=CustomJSONizer))
            encoded_table.write(line.encode("utf-8"))
        if first:
            encoded_table.write(b"}")
        else:
            encoded_table.write(b"\n}")
        # Describe the member the way ZipFile.writestr does; declaring its size
        # up front lets zipfile decide whether ZIP64 records are required.
        member_info: zipfile.ZipInfo = zipfile.ZipInfo(filename=filename,
                                                       date_time=time.localtime(time.time())[:6])
        member_info.compress_type = f_zip_ptr.compression
        member_info.external_attr = 0o600 << 16
        member_info.file_size = encoded_table.tell()
        encoded_table.seek(0)
        with f_zip_ptr.open(member_info, mode="w") as member:
            shutil.copyfileobj(encoded_table, member, 1 << 20)
