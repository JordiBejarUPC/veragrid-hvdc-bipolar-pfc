"""Extended DYR reader for the SAV Reader plugin."""

from pathlib import Path

from VeraGridEngine.IO.raw.psse_auxiliary import (
    PsseToken,
    PsseVersion,
    read_auxiliary_text,
    tokenize_psse,
)
from VeraGridEngine.IO.raw.versioned.base.dyr import (
    DynamicModelSchema,
    DyrRecord,
    RawDyr as DyrFile,
    UserDynamicModelSchema,
)
from VeraGridEngine.IO.raw.versioned.v33.dyr import RawDyrV33
from VeraGridEngine.IO.raw.versioned.v34.dyr import RawDyrV34
from VeraGridEngine.IO.raw.versioned.v35.dyr import RawDyrV35
from VeraGridEngine.IO.raw.versioned.v36.dyr import RawDyrV36

from sav_reader_plugin.dyr_models.dyr_library_schemas import (
    library_model_schema,
    library_user_model_schema,
)


class RawDyrV34Plugin(RawDyrV34):
    """PSS/E 34 DYR reader extended with reviewed renewable model layouts."""

    def get_model_schema(self, model: str) -> DynamicModelSchema | None:
        """Select a version 34 dynamic model schema.

        :param model: Source model identifier, case insensitive.
        :return: Dynamic model schema or None.
        """
        upper: str = model.upper()
        if upper == "REGCA1":
            return DynamicModelSchema(
                "REGCA1",
                ("TG", "RRPWR", "BRKPT", "ZEROX", "LVPL1", "VOLIM", "LVPNT1", "LVPNT0",
                 "IOLIM", "TFLTR", "KHV", "IQRMAX", "IQRMIN", "ACCEL"),
                ("LVPLSW",),
            )
        elif upper == "REPCA1":
            return DynamicModelSchema(
                "REPCA1",
                ("TFLTR", "KP", "KI", "TFT", "TFV", "VFRZ", "RC", "XC", "KC", "EMAX",
                 "EMIN", "DBD1", "DBD2", "QMAX", "QMIN", "KPG", "KIG", "TP", "FDBD1",
                 "FDBD2", "FEMAX", "FEMIN", "PMAX", "PMIN", "TG", "DDN", "DUP"),
                ("VCBUS", "FROMBUS", "TOBUS", "CKT", "VCFLAG", "REFFLAG", "FFLAG"),
                ("CKT",),
            )
        else:
            return super().get_model_schema(model)


class RawDyrV35Plugin(RawDyrV35):
    """PSS/E 35 DYR reader extended with the full plugin library schemas."""

    def get_model_schema(self, model: str) -> DynamicModelSchema | None:
        """Select a version 35 dynamic model schema with plugin library fallback.

        :param model: Source model identifier, case insensitive.
        :return: Dynamic model schema or None.
        """
        inherited: DynamicModelSchema | None = super().get_model_schema(model)
        if inherited is not None:
            return inherited
        else:
            return library_model_schema(model)

    def get_user_model_schema(self, name: str) -> UserDynamicModelSchema | None:
        """Select a version 35 user-written model schema with plugin library fallback.

        :param name: User model identifier, case insensitive.
        :return: User dynamic model schema or None.
        """
        inherited: UserDynamicModelSchema | None = super().get_user_model_schema(name)
        if inherited is not None:
            return inherited
        else:
            return library_user_model_schema(name)


class RawDyrV36Plugin(RawDyrV36):
    """PSS/E 36 DYR reader extended with the full plugin library schemas."""

    def get_model_schema(self, model: str) -> DynamicModelSchema | None:
        """Select a version 36 dynamic model schema with plugin library fallback.

        :param model: Source model identifier, case insensitive.
        :return: Dynamic model schema or None.
        """
        inherited: DynamicModelSchema | None = super().get_model_schema(model)
        if inherited is not None:
            return inherited
        else:
            return library_model_schema(model)

    def get_user_model_schema(self, name: str) -> UserDynamicModelSchema | None:
        """Select a version 36 user-written model schema with plugin library fallback.

        :param name: User model identifier, case insensitive.
        :return: User dynamic model schema or None.
        """
        inherited: UserDynamicModelSchema | None = super().get_user_model_schema(name)
        if inherited is not None:
            return inherited
        else:
            return library_user_model_schema(name)


def parse_dyr_plugin(
        text: str,
        source: str = "<dyr>",
        version: int | PsseVersion = PsseVersion.V36,
) -> DyrFile:
    """Parse DYR text using the plugin-extended version schemas.

    :param text: Complete DYR input.
    :param source: Diagnostic source label.
    :param version: PSS/E major version, 33 through 36.
    :return: Concrete version object with typed records and diagnostics.
    """
    result: DyrFile = DyrFile(source, version)
    if result.version == PsseVersion.V33:
        result = RawDyrV33(source)
    elif result.version == PsseVersion.V34:
        result = RawDyrV34Plugin(source)
    elif result.version == PsseVersion.V35:
        result = RawDyrV35Plugin(source)
    elif result.version == PsseVersion.V36:
        result = RawDyrV36Plugin(source)
    else:
        return result
    records: list[DyrRecord] = list()
    rejected: list[tuple[PsseToken, ...]] = list()
    pending: list[PsseToken] = list()
    start_line: int = 0
    invalid: bool = False
    trailing_comma: bool = False
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped: str = line.lstrip("\ufeff \t")
        if stripped.startswith(("!", "@", "//")) or stripped.upper().split(maxsplit=1)[:1] == ["COM"]:
            pass
        else:
            tokens: tuple[PsseToken, ...]
            slash: bool
            balanced: bool
            tokens, slash, balanced = tokenize_psse(stripped, comma_separated=True)
            if len(pending) == 0 and len(tokens) > 0:
                start_line = line_number
            elif len(pending) > 0 and trailing_comma and stripped.startswith(","):
                pending.append(PsseToken(""))
            elif len(pending) > 0 and trailing_comma and slash and len(tokens) == 0:
                pending.append(PsseToken(""))
            else:
                pass
            if len(pending) == 0 and stripped.startswith(","):
                start_line = line_number
                pending.append(PsseToken(""))
            else:
                pass
            pending.extend(tokens)
            if len(stripped) > 0:
                trailing_comma = stripped.rstrip().endswith(",")
            else:
                pass
            if not balanced:
                result.logger.add_error("Unterminated or malformed quoted DYR field", device=source, value=line_number)
                invalid = True
                recovery_slash: int = stripped.rfind("/")
                if (
                        not slash
                        and recovery_slash >= 0
                        and len(tokens) > 0
                        and tokens[-1].quoted
                        and "/" in tokens[-1].text
                        and (
                                stripped[recovery_slash + 1:].strip() == ""
                                or (recovery_slash > 0 and stripped[recovery_slash - 1].isspace())
                        )
                ):
                    slash = True
                else:
                    pass
            else:
                pass
            if slash and len(pending) > 0:
                if not invalid:
                    record: DyrRecord | None = result.parse_record(tuple(pending), start_line)
                    if record is not None:
                        records.append(record)
                    else:
                        rejected.append(tuple(pending))
                else:
                    rejected.append(tuple(pending))
                pending.clear()
                invalid = False
                trailing_comma = False
            else:
                pass
    if len(pending) > 0:
        rejected.append(tuple(pending))
        result.logger.add_error("DYR record missing terminating slash", device=source, value=start_line)
    else:
        pass
    result.records = tuple(records)
    result.rejected = tuple(rejected)
    return result


def read_dyr_plugin(file_name: str | Path, version: int | PsseVersion = PsseVersion.V36) -> DyrFile:
    """Read an encoded DYR file using the plugin-extended schemas.

    :param file_name: Input path.
    :param version: PSS/E major version, 33 through 36.
    :return: Version-specific dynamic assignments and diagnostics.
    """
    text: str = read_auxiliary_text(file_name)
    return parse_dyr_plugin(text, source=str(file_name), version=version)
