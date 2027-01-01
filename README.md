# Sudoku

A simple sudoku game for Android, written in Python with [Flet](https://flet.dev).

This is a learning project: it is built step by step with an agentic workflow
(issue → branch → tests → pull request → review → merge).

## Project layout

```
src/sudoku/core/   # game logic in pure Python (no UI code)
src/sudoku/ui/     # Flet user interface
tests/             # pytest tests
```

## Development

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync                      # create .venv and install dependencies
uv run flet run              # play in a desktop window
uv run pytest                # run tests
uv run ruff check .          # lint
uv run ruff format .         # format code
```

## Try it on a phone

The live preview shows each saved change on the phone at once, without installing an APK.

Once: install the [Flet app](https://play.google.com/store/apps/details?id=com.appveyor.flet)
on an Android phone.

Each time:

1. Connect the phone to the same network as the computer.
2. Start the preview on the computer:

   ```bash
   uv run flet run --android -r
   ```

3. In the Flet app tap **+** and enter the whole address printed after `App is running on:`,
   for example `http://192.168.1.10:8551/src/main.py`. It can change with the network.
   Scanning the QR code should open the same address.
4. Stop the preview with `Ctrl+C`.

If the page stays blank:

- Open the same address in Chrome on the phone. If the game works there, the Flet app is the
  problem: it can be older than Flet in this project and fail to draw something newer.
- Check that the address is complete, including `http://` and `/src/main.py`.

In the preview Python runs on the computer, so check speed, saving and the start of the app
with the APK.

## Android APK

GitHub Actions builds the APK (`.github/workflows/apk.yml`), for 64-bit ARM phones:

- **Pull requests** that change the build, and manual runs, make a test APK. It is an artifact
  of the run, signed with a throwaway key, so it cannot update an installed release.
- **Tags** `v<version>` publish a signed APK in
  [Releases](https://github.com/NewtEvans/sudoku/releases).

### Signing key (once)

All releases must be signed with the same key, or Android refuses to update the app.
Create the key outside the repository:

```bash
keytool -genkeypair -v -keystore ~/sudoku-upload.jks -storetype PKCS12 \
  -keyalg RSA -keysize 2048 -validity 10000 -alias upload
base64 -w0 ~/sudoku-upload.jks | gh secret set ANDROID_KEYSTORE_BASE64
gh secret set ANDROID_KEYSTORE_PASSWORD
```

Back up the file and its password. They cannot be recovered, and GitHub does not show secrets.

### Release

1. In a pull request, raise the version with `uv version --bump minor`.
2. After the merge, tag `main`:

```bash
git switch main && git pull
git tag "v$(uv version --short)"
git push origin "v$(uv version --short)"
```

3. Open Releases on the phone, download the APK and install it.
