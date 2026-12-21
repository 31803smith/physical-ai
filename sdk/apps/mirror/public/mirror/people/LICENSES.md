# The rooms' people: licences

Every model here is by **Quaternius**, from Poly Pizza, under **CC0 1.0** (public domain dedication):
https://creativecommons.org/publicdomain/zero/1.0/

| File | Model | Author | Source | Licence |
| --- | --- | --- | --- | --- |
| casual-man.glb | Casual Character | Quaternius | https://poly.pizza/m/kZ3DmIoGip | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| business-man.glb | Business Man | Quaternius | https://poly.pizza/m/JFrLIKqvCH | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| hoodie.glb | Hoodie Character | Quaternius | https://poly.pizza/m/gKLBoRsyKe | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| beach.glb | Beach Character | Quaternius | https://poly.pizza/m/DojKLcO34E | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| punk-man.glb | Punk | Quaternius | https://poly.pizza/m/BTALZymknF | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| punk-woman.glb | Punk | Quaternius | https://poly.pizza/m/djXoqejw6w | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| casual-woman.glb | Animated Woman | Quaternius | https://poly.pizza/m/qJ2gsTUBHL | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| dress-woman.glb | Animated Woman | Quaternius | https://poly.pizza/m/nIItLV9nxS | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |

## What we changed (the same for every file)

Done with glTF-Transform (`@gltf-transform/core`, `functions`):

- Removed all 24 animation clips, the UVs (the models have no textures) and the vertex colours (all white).
- Set each joint's rest pose to the skin's bind pose (a T-pose), so the rooms' posing (`src/mirror/retarget.ts`)
  starts from it.
- Moved the skinned meshes' own nodes onto the armature's transform (a few sat 7 mm off; glTF ignores it, three.js
  doesn't).
- Smoothed the normals: each vertex takes the mean of the faces at its position, keeping edges sharper than 60° hard,
  so the flat-shaded models sit better next to the rooms' realistic props.
- Materials: metalness 0 and roughness 0.85 (0.62 for skin, hair and eyes), not the original 0.4 metal; the gold and
  earrings keep theirs.
- Compressed with meshopt (`EXT_meshopt_compression`, `KHR_mesh_quantization`).

In the rooms, each person's top (shirt, jacket, hoodie or dress) is recoloured to their scene colour at run time;
the files keep their own colours.
