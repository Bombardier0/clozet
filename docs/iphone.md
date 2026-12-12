# Using Clozet on an iPhone

Clozet is a web app that works in iPhone Safari and can be added to the home
screen, where it opens full screen like an app. There is no native iOS app.

## 1. Open it from your phone

The dev stack already listens on your whole network (`docker compose` publishes
ports 5173 and 8000 on every interface, and Vite runs with `host: true`).

1. Put the phone on the same Wi-Fi as the computer running `docker compose up`.
2. Find the computer's local IP address:
   - macOS: `ipconfig getifaddr en0` (or System Settings > Wi-Fi > Details)
   - Linux: `hostname -I`
   - Windows: `ipconfig`, the IPv4 address of your Wi-Fi adapter
3. On the phone, open `http://<that IP>:5173`, for example
   `http://192.168.1.23:5173`.

   On a Mac you can also use its Bonjour name, such as
   `http://your-mac.local:5173` (System Settings > General > Sharing shows
   it). Vite allows any `.local` name.

If the page does not load:

- macOS may ask whether Docker (or Node) may accept incoming connections.
  Allow it, or check System Settings > Network > Firewall.
- Some guest or office networks block devices from reaching each other. A
  phone hotspot or your home network works.
- Only the app port (5173) needs to be reachable: it proxies `/api` and
  `/media` to the backend.

Plain `http://` is fine for everything Clozet does today, including the camera.
(The one API that needed https, `crypto.randomUUID`, now has a fallback.)

## 2. Add it to the home screen

In Safari, tap **Share** then **Add to Home Screen**. Clozet opens full screen
with its own icon. iOS may keep the home screen app's storage apart from
Safari's, so you might have to sign in once more there.

## What is adapted for phones

- **Bottom tab bar** for Closet, Outfits, Feed and People, inside the iPhone
  safe areas (notch, Dynamic Island, home indicator).
- **Camera upload:** "Take a photo" opens the camera, "Choose photos" opens the
  library. Photos are shrunk in the browser to at most 2048 px and sent as
  JPEG, so 10 to 25 MB iPhone photos (and HEIC) upload quickly and fit the
  backend's size limit. EXIF rotation is applied first.
- **Outfit builder:** swipe across the model to turn it (front, sides, back);
  drag sideways on the 360° turn to spin it.
- **Garment details** open as a sheet from the bottom.
- Two columns of garments, sideways-scrolling filter chips, tap targets of at
  least 44 px for the main controls, and 16 px text in fields so iOS does not
  zoom in when you type.

## Not done yet

- No offline mode (no service worker): the app needs the server to be running.
- Reaching it away from home needs a tunnel or a deployment, for example
  Tailscale or Cloudflare Tunnel in front of port 5173.
