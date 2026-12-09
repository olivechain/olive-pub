# Timestamps

`MANIFEST.sha256` lists the SHA-256 hash of the paper, of each release
archive, and of every file in this repository as first published, together
with the commit of the private development repository at the time of
publication.

`MANIFEST.sha256.ots` is an OpenTimestamps proof: it shows that the manifest
existed no later than the Bitcoin block that commits to it. To verify:

```
pip install opentimestamps-client
ots verify timestamps/MANIFEST.sha256.ots
sha256sum -c timestamps/MANIFEST.sha256      # from the repository root
```

Status: stamped on 2026-12-09 (manifest SHA-256
`ccb46b6d359a691de61c3e6939d3352161c08357c46c8e275adc8f2fdba5ac35`) and submitted to four
OpenTimestamps calendars. The proof is complete once a Bitcoin block includes it
(`ots upgrade` replaces the pending attestations with the block's); until then,
`ots verify` reports it as pending.

The paper's posting date on the IACR Cryptology ePrint Archive is a second,
independent record.
