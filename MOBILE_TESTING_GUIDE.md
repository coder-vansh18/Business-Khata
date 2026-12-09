# Business Khata — Mobile PWA & Offline Testing Guide (`MOBILE_TESTING_GUIDE.md`)

## 1. Automated Verification Status
- **Verified**:
  - PWA build (`vite-plugin-pwa`): generates `dist/manifest.webmanifest`, `dist/sw.js`, `dist/workbox-*.js`.
  - Responsive layouts at `360×800`, `375×812`, `768×1024`, `1280×800` with `0` horizontal overflow and `0` console/network errors.
  - Backend `/api/v1/sync/batch` idempotency verified via Pytest.
- **Requires Manual Physical-Device Testing (After Cloud HTTPS Deploy)**:
  - iPhone Safari **Add to Home Screen** (`standalone` mode).
  - Android Chrome **Install App** prompt.
  - Real Airplane Mode / Offline -> Online sync test on physical phone.

## 2. iPhone Safari Installation & Test Checklist
1. Open your deployed Vercel HTTPS URL in **Safari** on iPhone.
2. Tap the **Share** button → **Add to Home Screen** → **Add**.
3. Switch off your laptop completely.
4. Open **Business Khata** from the iPhone Home Screen:
   - Verify it opens full-screen without Safari URL bar (`standalone` mode).
   - Log in, create a test sale, refresh, and verify data persists in Neon PostgreSQL.
   - Open on a second phone/browser and verify both devices see the same synchronized data.
   - Test **Reports → Export PDF / Export Excel**.

## 3. Manual Offline Sync Verification
1. While logged in on your phone, turn on **Airplane Mode** (or disable Wi-Fi & Mobile Data).
2. Verify the top badge turns **Offline**.
3. Record a Sale in **Add Entry** → **Save & Post**. Verify it queues locally and shows **1 Pending Sync**.
4. Turn off **Airplane Mode** and wait a few seconds (or tap **Sync Now**).
5. Refresh the page and verify the transaction appears **once** (no duplicates).
