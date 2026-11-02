import json
from VeraGridEngine.Templates.Rms.load1_rms_template import get_load1_rms_template, VarFactory
from VeraGridEngine.Utils.Symbolic.symbolic_io import BlockParser, BlockSaver


vf = VarFactory()
saver = BlockSaver(var_factory=vf)
templ = get_load1_rms_template(var_factory=vf, name="pepe")
js = saver.save_block(blk=templ.block, main=True)

print(js)

with open("pepe.block", "w") as fle:
    json.dump(js, fle)

# ----------------------------------------------------------------------------------------------------------------------

with open("pepe.block", "r") as fle:
    js2 = json.load(fle)

vf2 = VarFactory()
parser = BlockParser(var_factory=vf2, logger=None, procedural_logic_codec=None)
bl2 = parser.parse_block(blocks_data=js2, main_block_uid=int(js2['uid']))


print()
