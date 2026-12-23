# Stephen's Case - Java 1.17.1 to Bedrock 26.70 port

Source, tools and converters used to build the Bedrock `.mcworld` files on the
[Horror release](https://github.com/JebetrexxMC/PHA/releases/tag/Horror).

| Folder | Contents |
|---|---|
| `java_world/` | Original Java 1.17.1 world (Anvil regions, level.dat) |
| `java_resource_pack/` | Original Java resource pack (models, textures, sounds) |
| `bedrock_base_world/` | Bedrock base world the builds start from |
| `bedrock_v5_packs/` | Generated behavior + resource packs of the latest build |
| `tools/` | Python/JS converters and build scripts |
| `data/` | Extracted intermediate data (Java/Bedrock command blocks, entities, signs, decor, levers); the tools read these from `/tmp` |

## Build
```
cp port/data/*.json /tmp/
cd port/tools
python3 build_v4.py                  # base conversion: decor, signs, latches, command blocks, scripts
python3 build_v5.py --skip-v4        # v5 layer: lighting, doors, slowness, attachables, sounds
python3 mkworld.py ../v5 <out_dir>   # assemble a world folder
```
The tools assume the workspace layout `pha/{tools,jrp,java,bed,v4,v5}`; symlink
`java_resource_pack -> jrp`, `java_world -> java`, `bedrock_base_world -> bed` when building from the repo.

`tools/testbp/` is a GameTest behavior pack that drives a Bedrock Dedicated Server
(`tools/bdsctl.sh`) for automated checks.
