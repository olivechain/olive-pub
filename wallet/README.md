# Olive wallet: user guide

Olive-Qt is the desktop wallet for Olive. It runs a full Olive node on your
computer and keeps your keys there. Every payment it makes is signed with
SLH-DSA, a hash-based signature that quantum computers are not known to break.

This guide is for version 0.2.1, which joins the **Olive demo network**. Coins
on the demo network are for testing only and have no value.

**A full node in 2 GB.** The wallet downloads and checks every block and every
signature itself; it trusts no server. To save disk space it keeps only the
most recent 2 GB of blocks and deletes older ones after checking them. If you
want to keep the whole chain, for example to serve old blocks to other nodes,
untick **Limit block chain storage** on first start (section 3), or later under
**Settings > Options**.

**Command-line programs.** The Windows installer also installs `olived`,
`olive-cli`, `olive-tx` and `olive-wallet` (in the `daemon` folder of the
install directory); the Linux archive contains them as well. The macOS download
is the app only; for the command-line programs on a Mac, use release v0.1.0.

## 1. What you need

- Windows 10 or 11 (64-bit), macOS 13 or later on an Apple silicon Mac
  (M1 or newer), or a 64-bit Linux with glibc 2.35 or newer (Ubuntu 22.04,
  Debian 12 and later).
- About 3 GB of free disk space. The wallet keeps only the most recent
  blocks (2 GB by default).
- An internet connection. The wallet connects out to `demo.olivechain.org`
  on port 38533; you do not need to open any ports on your router.

## 2. Install

Download the file for your system from the Releases page of
https://github.com/olivechain/olive-pub and check its SHA-256 checksum
against `SHA256SUMS` on the same page.

### Windows

1. Run `olive-qt-0.2.1-win64-setup.exe`.
2. Windows may show "Windows protected your PC", because the installer is not
   yet signed. Click **More info**, then **Run anyway**.
3. Follow the installer. It installs to `C:\Program Files\Olive` and adds
   **Olive** to the Start menu.

### macOS

1. Double-click `olive-qt-0.2.1-arm64-apple-darwin.zip`. It unpacks to
   `Olive-Qt.app`.
2. Drag `Olive-Qt.app` into your **Applications** folder.
3. Open it. The first time, macOS says it cannot check the app for malicious
   software, because the app is not yet notarized by Apple. Click **Done**,
   then open **System Settings > Privacy & Security**, scroll down and click
   **Open Anyway** next to the message about Olive-Qt. Confirm with your
   password. After this the app opens normally.

### Linux

1. Unpack the archive:
   `tar xzf olive-qt-0.2.1-x86_64-linux-gnu.tar.gz`
2. Start the wallet:
   `olive-qt-0.2.1-x86_64-linux-gnu/bin/olive-qt`

## 3. First start

1. A welcome window asks where to keep Olive's data. The default is fine:

   | System  | Data folder |
   |---------|-------------|
   | Windows | `C:\Users\<you>\AppData\Local\Olive` |
   | macOS   | `~/Library/Application Support/Olive` |
   | Linux   | `~/.olive` |

2. **Limit block chain storage** is already ticked (2 GB). Leave it ticked
   unless you want to keep every block.
3. Click **OK**. The wallet connects to the demo network and downloads the
   blocks. The bar at the bottom shows how far behind it is; this takes a few
   minutes on the demo network. The title bar shows `[signet]`: the demo
   network is a signet, a test network whose blocks are signed by its
   operator.

## 4. Create your wallet

1. On the **Welcome to Olive** page, click **Create a new wallet**.
2. Give it a name, and tick **Encrypt Wallet**. You will be asked for a
   password; the wallet asks for it every time you send coins. Choose one
   you will not forget: it cannot be recovered.
3. Click **Create**. Making the keys takes a few seconds.
4. **Your recovery phrase.** The wallet shows 24 words, once. Write them on
   paper, in order, and keep the paper somewhere safe and private.
   - These words are the only way to get your wallet back if your computer
     is lost or broken.
   - Anyone who sees them can take your coins. Do not photograph them, type
     them into a website, email them, or store them in a cloud note.
   - The words cannot be copied from the window, on purpose.
5. Tick **I have written down all 24 words in order** and click **Next**.
6. Type the three words the wallet asks for (for example words 9, 14 and
   19) from your paper, and click **Done**.

The wallet is ready. The **Overview** page shows your balance.

## 5. Get test coins

1. Choose **Help > Get Test Coins…**. The wallet makes a new receiving
   address for you and opens the demo faucet in your web browser, with that
   address already filled in.
2. On the faucet page, click the button to request coins. The faucet sends
   1 OLV, once a day for each address and each internet connection.
3. The payment appears under **Transactions** within a minute, as
   unconfirmed. It is confirmed in the next block (about every 10 minutes).

## 6. Receive coins

1. Open the **Receive** tab.
2. Optionally type a label (for example who is paying you), then click
   **Create new receiving address**.
3. The wallet shows the address (it starts with `tolv1`) and a QR code. The
   payer can scan the QR code, or you can copy the address with
   **Copy Address** and send it to them. A new
   address for each payment is best for privacy; all of them belong to your
   wallet and are covered by your recovery phrase.

## 7. Send coins

1. Open the **Send** tab.
2. Paste the recipient's address into **Pay To** and enter the **Amount**.
3. Under **Transaction Fee**, the recommended fee is fine.
4. Click **Send**, check the summary, and confirm. If the wallet is
   encrypted, it asks for your password.

Olive transactions are larger than Bitcoin's (about 2,100 virtual bytes for
a simple payment, because each quantum-resistant signature is 7,856 bytes),
so fees in OLV per payment are higher than the same fee rate would cost on
Bitcoin.

## 8. Restore a wallet from its recovery phrase

Use this on a new computer, or after reinstalling.

1. Install the wallet and let it start (sections 2 and 3).
2. On the welcome page click **Restore from recovery phrase**, or choose
   **File > Restore from Recovery Phrase…**.
3. Enter a wallet name and the 24 words, separated by spaces, in order.
4. Leave **Phrase passphrase** empty unless you added one when the wallet was
   made (the desktop wallet does not add one).
5. Keep **Encrypt the restored wallet with a password** ticked, and click
   **Restore**.

The wallet rebuilds the same keys and looks for your coins in the blocks it
has. Because the wallet keeps only recent blocks (section 3), it may not be
able to see very old payments; it warns you if so. In that case untick
**Limit block chain storage** under **Settings > Options** and restart, so
that the wallet downloads the whole chain once.

## 9. Keep your wallet safe

- Your 24 words on paper are your backup. **File > Backup Wallet…** also
  saves a copy of the wallet file, which you can keep on a USB stick; it is
  protected by your wallet password if you encrypted the wallet.
- To add a password later: **Settings > Encrypt Wallet…**. To change it:
  **Settings > Change Passphrase…**.
- Never give your words or your wallet file to anyone who offers "support".
  The Olive project will never ask for them.

## 10. Troubleshooting

| Problem | What to do |
|---|---|
| "Connecting to peers…" does not go away | Check your internet connection. Some company or school networks block outgoing port 38533; try another network. |
| Balance is 0 after restoring | Wait until the bar at the bottom says the wallet is up to date. If the coins are old, see the end of section 8. |
| Payment stays unconfirmed | The demo network makes a block about every 10 minutes; wait for the next one. |
| macOS says the app is damaged | Open Terminal and run `xattr -dr com.apple.quarantine /Applications/Olive-Qt.app`, then open it again. |
| Faucet says you were already paid today | The faucet pays each address and each internet connection once a day; try again tomorrow. |

## 11. Uninstall

- **Windows**: Settings > Apps > Olive > Uninstall.
- **macOS**: move `Olive-Qt.app` to the Trash.
- **Linux**: delete the unpacked folder.

Uninstalling does not delete your wallet or blocks. They stay in the data
folder from section 3; delete that folder too only if you have your 24 words
written down, or no longer need the wallet.
