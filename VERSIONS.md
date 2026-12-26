# Auto Totem 2.1.1, supported Minecraft versions

This build supports Minecraft **1.21.9-1.21.10** (compiled against 1.21.9, accepted by
`fabric.mod.json` as `>=1.21.9 <=1.21.10`). One jar works for every version in its range.
All 26 stable Fabric versions from 1.20 to 26.4.1 are covered by the 12 range builds:
1.20-1.20.1, 1.20.2-1.20.4, 1.20.5-1.20.6, 1.21-1.21.4, 1.21.5, 1.21.6-1.21.8, 1.21.9-1.21.10, 1.21.11, 26.1-26.1.2, 26.2, 26.3, 26.4-26.4.1.

| Minecraft | Versions | Branch | Tag | Java | Fabric API | Gradle | Toggle key |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1.20-1.20.1 | 2 | [1.20-1.20.1](https://github.com/MrLan112/Auto-Totem/tree/1.20-1.20.1) | `v2.1.1-mc1.20-1.20.1` | 17 | 0.83.0+1.20 | 9.2.1 | O |
| 1.20.2-1.20.4 | 3 | [1.20.2-1.20.4](https://github.com/MrLan112/Auto-Totem/tree/1.20.2-1.20.4) | `v2.1.1-mc1.20.2-1.20.4` | 17 | 0.91.6+1.20.2 | 9.2.1 | O |
| 1.20.5-1.20.6 | 2 | [1.20.5-1.20.6](https://github.com/MrLan112/Auto-Totem/tree/1.20.5-1.20.6) | `v2.1.1-mc1.20.5-1.20.6` | 21 | 0.97.8+1.20.5 | 9.2.1 | O |
| 1.21-1.21.4 | 5 | [1.21-1.21.4](https://github.com/MrLan112/Auto-Totem/tree/1.21-1.21.4) | `v2.1.1-mc1.21-1.21.4` | 21 | 0.102.0+1.21 | 9.2.1 | O |
| 1.21.5 | 1 | [1.21.5](https://github.com/MrLan112/Auto-Totem/tree/1.21.5) | `v2.1.1-mc1.21.5` | 21 | 0.128.2+1.21.5 | 9.2.1 | O |
| 1.21.6-1.21.8 | 3 | [1.21.6-1.21.8](https://github.com/MrLan112/Auto-Totem/tree/1.21.6-1.21.8) | `v2.1.1-mc1.21.6-1.21.8` | 21 | 0.128.2+1.21.6 | 9.2.1 | O |
| 1.21.9-1.21.10 | 2 | [1.21.9-1.21.10](https://github.com/MrLan112/Auto-Totem/tree/1.21.9-1.21.10) | `v2.1.1-mc1.21.9-1.21.10` | 21 | 0.134.1+1.21.9 | 9.2.1 | O |
| 1.21.11 | 1 | [1.21.11](https://github.com/MrLan112/Auto-Totem/tree/1.21.11) | `v2.1.1-mc1.21.11` | 21 | 0.141.7+1.21.11 | 9.2.1 | O |
| 26.1-26.1.2 | 3 | [26.1-26.1.2](https://github.com/MrLan112/Auto-Totem/tree/26.1-26.1.2) | `v2.1.1-mc26.1-26.1.2` | 25 | 0.145.1+26.1 | 9.6.0 | O |
| 26.2 | 1 | [26.2](https://github.com/MrLan112/Auto-Totem/tree/26.2) | `v2.1.1-mc26.2` | 25 | 0.161.2+26.2 | 9.6.0 | O |
| 26.3 | 1 | [26.3](https://github.com/MrLan112/Auto-Totem/tree/26.3) | `v2.1.1-mc26.3` | 25 | 0.170.0+26.3 | 9.6.0 | J |
| 26.4-26.4.1 | 2 | [main](https://github.com/MrLan112/Auto-Totem/tree/main) | `v2.1.1-mc26.4-26.4.1` | 25 | 0.169.4+26.4 | 9.9.4 | J |

Each range is a complete Gradle project on its own branch: `./gradlew build` inside it,
the jar ends up in `build/libs/` as `autototem-<range>-2.1.1.jar`. The default
toggle key is `O` on 26.2 and older and `J` on 26.3 and newer (`B` always opens settings).
Both can be rebound in Controls.

`fabric.mod.json` in each build declares the full supported Minecraft range, so the same
jar loads on every version listed for its range.
