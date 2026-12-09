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

The paper's posting date on the IACR Cryptology ePrint Archive is a second,
independent record.
