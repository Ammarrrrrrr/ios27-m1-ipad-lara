# Device profile

`iPad13,4-24A446.signed.v4.json` is the signed `iPad13,4` / iPadOS 27.0.1
(`24A446`) lara profile originally captured from the device. It is the profile
embedded by the Filza and Cyanide integrations (SHA-256
`9e482d93e836c991be2aa5155121dd614628227d2acd90ef1581afb5a94becff`).

The standalone lara v1.0.31 build uses a later signed revision of the same
profile in `patches/lara-f2-v1.0.31/assets/`
(`iPad13_4-24A446.signed.v4.json`, SHA-256 `6b3b592b…`).

Other local files in this directory (device logs, old IPAs, install metadata,
slide cache) are intentionally untracked: the earlier `lara.log` is a failed
v1.0.25 attempt and does not reflect the working PTOV run.
