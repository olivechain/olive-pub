# Joining the Olive demo network

The demo network is an Olive test network run by the project. Blocks are
signed by the project's SLH-DSA key every 10 minutes (it is a "signet");
everything else works as specified: script-tree outputs, SLH-DSA
signatures, the validation budget, the adaptive block weight limit and the
reward pool. Coins on it have no value.

Status page and faucet: http://demo.olivechain.org:8080/

## 1. Download

From [Releases](https://github.com/olivechain/olive-pub/releases), download
the archive for your system and `SHA256SUMS`, and check it:

```
sha256sum -c --ignore-missing SHA256SUMS          # Linux
shasum -a 256 -c --ignore-missing SHA256SUMS      # macOS
Get-FileHash olive-*-win64.zip                     # Windows (PowerShell), compare by eye
```

The 0.1.0 release is marked as a pre-release.

Unpack it. The programs are in `bin/`: `olived` (the node), `olive-cli`
(commands), `olive-wallet` and `olive-util`. On Linux they need glibc 2.34
or newer (Ubuntu 22.04, Debian 12 and later). The macOS build is for Apple
silicon (M1 and later) with macOS 13 or newer; it is not notarized by
Apple, so after unpacking clear the download flag once, or macOS refuses to
run the programs:

```
tar xzf olive-0.1.0-arm64-apple-darwin.tar.gz
xattr -dr com.apple.quarantine olive-0.1.0-arm64-apple-darwin
cd olive-0.1.0-arm64-apple-darwin
```

## 2. Get the network configuration

Download `olive-demo.conf` from the status page (http://demo.olivechain.org:8080/olive-demo.conf)
into the unpacked folder. It names the network's signing challenge and the
demo node to connect to. If the status page is unreachable, create the file
yourself with this content:

```
signet=1
[signet]
signetchallenge=5220732af128473f607d2e84eedafef314bc37b0be7e87e1b1cf3c1755542834486c
signetseednode=demo.olivechain.org:38533
addnode=demo.olivechain.org:38533
fallbackfee=0.00010000
```

The challenge is the network's identity: `52 20 <32 bytes>` is a witness
version 2 output committing to the script tree of the project's SLH-DSA
block-signing key, and every block must carry a valid signature for it. The
demo node listens on port 38533. The network started on December 9, 2026.

## 3. Start a node

Linux and macOS (from the unpacked folder):

```
CONF="$PWD/olive-demo.conf"
bin/olived -conf="$CONF" -daemon
bin/olive-cli -conf="$CONF" -rpcwait getblockchaininfo
```

Windows (Command Prompt, from the unpacked folder):

```
bin\olived.exe -conf=%CD%\olive-demo.conf
:: in a second window:
bin\olive-cli.exe -conf=%CD%\olive-demo.conf getblockchaininfo
```

The node keeps its data in `~/.olive/signet` (Linux),
`~/Library/Application Support/Olive/signet` (macOS) or
`%LOCALAPPDATA%\Olive\signet` (Windows). It is in sync when `blocks` equals
`headers`.

## 4. Make a wallet and get test coins

```
bin/olive-cli -conf="$CONF" createwallet demo
bin/olive-cli -conf="$CONF" getnewaddress
```

The address starts with `tol1z`: a witness version 2 output that commits to
a script tree whose one leaf checks an SLH-DSA signature. Paste it into the
faucet on the status page. The coins arrive with the next block, within
about 10 minutes:

```
bin/olive-cli -conf="$CONF" getbalance
```

## 5. Send a payment and look at it

```
bin/olive-cli -conf="$CONF" sendtoaddress <another tol1z address> 0.1
bin/olive-cli -conf="$CONF" gettransaction <txid> true true
```

In the decoded transaction, the input's witness holds three items: the
7,856-byte SLH-DSA signature, the leaf script
(`<33-byte versioned key> OP_CHECKSIGSLHDSA`, 35 bytes) and the one-byte
control block. A one-input, two-output payment weighs 8,448 weight units
(2,112 virtual bytes). Signing took about 0.2 seconds; every node verifies
it in about 0.2 milliseconds.

## Local experiments

`bin/olived -regtest` starts a private chain on your own machine, where you
can mine blocks yourself (`generatetoaddress`). The prototype binaries run
only the demo network and regtest; they cannot start or join a main network.

## Stop

```
bin/olive-cli -conf="$CONF" stop
```
