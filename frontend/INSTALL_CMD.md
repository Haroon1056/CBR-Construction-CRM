# CBR Construction CRM — Module 0.8 Auth Screens UI Refinement

**Purpose:** Match the supplied RoofPro login-page layout with CBR logo red/blue, local architectural image, and a FIXED desktop viewport. No authentication behavior is changed.

**Project:** `C:\projects\CBR-Construction` on Windows. Use **CMD**. Do not replace your current `App.tsx` with an old download; it contains important newer verified functionality (emails, password management, invitations, sessions, team and security UI).

## Files and destinations

| Downloaded file | Destination relative to `frontend` |
| --- | --- |
| `cbr-auth-layout.css` | `src\styles\cbr-auth-layout.css` |
| `cbr-auth-roof.jpg` | `public\brand\cbr-auth-roof.jpg` |
| `PasswordPageLayout.tsx` | `src\features\accounts\components\PasswordPageLayout.tsx` |
| `APPLY_AUTH_UI.py` | `APPLY_AUTH_UI.py` (frontend root, temporary installer) |

The roof image is cropped from **the reference mockup supplied by the user**, with the original branding and interface elements excluded. For a public production site, use a company-owned or properly licensed construction photo if the reference's image rights are not clear.

## 1. Create folders and back up working files

```bat
cd /d C:\projects\CBR-Construction\frontend

if not exist src\styles mkdir src\styles
if not exist public\brand mkdir public\brand
if not exist src\features\accounts\components mkdir src\features\accounts\components

copy src\App.tsx src\App.before-auth-visual.txt
copy src\features\accounts\components\PasswordPageLayout.tsx src\features\accounts\components\PasswordPageLayout.before-auth-visual.txt
```

If your PasswordPageLayout file does not exist at that location, **do not blindly create a duplicate**. Locate the actual file imported by `ForgotPasswordPage.tsx` and update that one.

## 2. Copy the visual files

- Save `cbr-auth-layout.css` as `frontend\src\styles\cbr-auth-layout.css`.
- Save `cbr-auth-roof.jpg` as `frontend\public\brand\cbr-auth-roof.jpg`.
- Save the new `PasswordPageLayout.tsx` as `frontend\src\features\accounts\components\PasswordPageLayout.tsx` (this restyles Forgot/Reset Password without changing their logic).
- Save `APPLY_AUTH_UI.py` as `frontend\APPLY_AUTH_UI.py`.

## 3. Update only the layout markup in your CURRENT App.tsx

Recommended: run the safe patcher. It finds `function AuthPage`, changes only five `className` strings inside it, updates the login heading, and adds one CSS import. It automatically backs up your current App.tsx and **aborts without writing anything** if the expected layout is different.

```bat
cd /d C:\projects\CBR-Construction\frontend
python APPLY_AUTH_UI.py
```

Expected: `Updated src/App.tsx (presentation only).` A timestamped backup is written beside it.

The script **does not** modify `AuthPage`'s existing `handleSubmit`, `handleGoogle`, queries, routes, token processing, workspace switching, session synchronization, or any other component. If the script prints `ERROR`, do not overwrite your `App.tsx` with any supplied older sample. Use the manual fallback below, or share the current `AuthPage` markup for a one-off patch.

### Manual fallback (only if patcher could not identify the markup)

Inside the existing `AuthPage` in `src/App.tsx`:

1. Import the new CSS after `cbr-brand-theme.css`:

```tsx
import "./styles/cbr-auth-layout.css";
```

2. On the OUTERMOST `<div>` of AuthPage change only its className to `cbr-auth-page`.
3. On the immediately nested large grid `<div>` change only its className to `cbr-auth-frame`.
4. On the left `<section className="auth-background ...">`, ensure the class starts with `auth-background cbr-auth-hero`. Preserve existing JSX inside, but remove its `min-h-[650px]` class.
5. On the right `<section>` wrapping the form, change only its className to `cbr-auth-content`.
6. On the inner `<div>` wrapping the heading, form, Google button, and links, add the `cbr-auth-form-inner` class.
7. Optionally change just the login display heading from `Sign in to your account` to `Welcome Back`.

Do **not** delete or replace form JSX, Google OAuth callbacks, Forgot Password links, email verification components, account/session query hooks, or API calls.

## 4. Verify on Windows

```bat
cd /d C:\projects\CBR-Construction\frontend
npm run lint
npm run build
npm run dev
```

Check these pages:

- `http://127.0.0.1:5173/` — Login, local image, Google login, forgot password link.
- `http://127.0.0.1:5173/register` — Registration; if desktop is short, scroll **inside the form**.
- `http://127.0.0.1:5173/forgot-password` — Matching split-panel recovery UI.
- `http://127.0.0.1:5173/reset-password` — Matching split-panel layout, but password-reset action requires a **valid actual link**, not just this bare URL.
- `http://127.0.0.1:5173/brand/cbr-auth-roof.jpg` — Test local image location.

At 1536×1024 (100% browser zoom), the whole sign-in panel should sit inside the viewport with no body scrollbar. At approximately 1365×637, the outer desktop page stays fixed and, when necessary, only the form panel scrolls. Mobile/tablet naturally scroll, and the photo hides to prioritize form readability.

Test login with email/password and Google, Forgot Password navigation, and Create Account. Since authentication code is preserved, backend account tests do **not** need to be rerun solely for a visual change, but running `python manage.py test accounts` again is a valid later regression check.

## Troubleshooting

- Image missing: check the exact name `public\brand\cbr-auth-roof.jpg`; don't put it under `src\assets`.
- Horizontal or vertical browser scrollbar: check that `cbr-auth-page` and `cbr-auth-frame` are present in the actual rendered AuthPage; old `min-h-screen` wrapper classes should have been replaced.
- No photo: ensure `src\styles\cbr-auth-layout.css` was imported **after** the brand theme.
- Password recovery page unchanged: confirm the existing page imports `../components/PasswordPageLayout`, and you replaced that existing component file.
- Registration too tall: use the right panel's own scroll area; never hide inputs behind `overflow:hidden` on the form itself.
- Auth page still old: force refresh (`Ctrl+Shift+R`) and check that Vite is serving the latest files.

## Important separate security note

Your Django `check --deploy` output reported six warnings. **Do not enable HTTPS-only secure cookies locally over HTTP**, because they would interfere with localhost testing. Before actual production deployment, use environment-based settings and address `SECRET_KEY`, `DEBUG`, HTTPS redirect/HSTS, CSRF and session cookie secure flags, and trusted proxy configuration. These production settings are separate from this frontend-only UI change.
