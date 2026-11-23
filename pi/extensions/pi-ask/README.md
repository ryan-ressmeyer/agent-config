# Vendored pi-ask

Source: [`@nguyenquangthai/pi-ask` 0.2.3](https://www.npmjs.com/package/@nguyenquangthai/pi-ask/v/0.2.3) by QuangThai. The original MIT license is in `LICENSE`. The packaged `src/*.ts` files are vendored here; the fullscreen integration changes only `index.ts`.

In fullscreen Pi, the pending form lives in its tool row. PageUp/PageDown and the mouse wheel scroll the transcript without moving keyboard focus away from the form. Regular mode still shows the form in the editor area.

Run `node --test tests/pi-ask.test.mjs` from the repository root with `pi` and `tmux` on `PATH`. The test runs Pi 1.5.2's fullscreen and regular renderers in isolated tmux panes, using a local model fixture that makes no requests.
