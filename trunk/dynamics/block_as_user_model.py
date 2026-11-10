import json
from pathlib import Path
from typing import Any, Dict

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.load_characteristics.load1_rms_template import get_load1_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic_io import BlockParser, BlockSaver
from VeraGridEngine.Utils.procedural_logic import ProceduralLogicCodec


vf1: VarFactory = VarFactory()
saver: BlockSaver = BlockSaver(var_factory=vf1)
templ: RmsModelTemplate = get_load1_rms_template(var_factory=vf1, name="pepe")
saver.save_block(blk=templ.block)

# A block references the symbolic registries by UID, so the JSON document must
# carry the same complete symbolic payload used by VeraGrid project files.
js1: Dict[str, Any] = dict(
    vars=saver.get_vars_to_save(),
    consts=saver.get_const_to_save(),
    diff_vars=saver.get_diff_vars_to_save(),
    shared_references=saver.get_shared_references_to_save(),
    connections=saver.get_connections_to_save(),
    blocks=saver.get_blocks(),
)
block_file_path: Path = Path("pepe.block.json")
block_file_path.write_text(json.dumps(js1, indent=4), encoding="utf-8")

# ----------------------------------------------------------------------------------------------------------------------

js2: Dict[str, Any] = json.loads(block_file_path.read_text(encoding="utf-8"))

vf2: VarFactory = VarFactory()
parser: BlockParser = BlockParser(
    var_factory=vf2,
    logger=None,
    procedural_logic_codec=ProceduralLogicCodec(),
)

bl2: Block = parser.parse(data=js2)[0]

print(bl2)
