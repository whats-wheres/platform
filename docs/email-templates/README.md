# Email Templates for Supabase Authentication

This directory contains brand-compliant email templates for WhatsWhere's Supabase authentication system.

## Templates Included

### 1. `confirm-signup.html`
- **Purpose**: Email verification for new user registration
- **Trigger**: When users sign up with email/password
- **Expiry**: 24 hours
- **Subject**: `Verify your WhatsWhere account`

### 2. `magic-link.html`
- **Purpose**: Passwordless sign-in via email link
- **Trigger**: When users request magic link authentication
- **Expiry**: 1 hour
- **Subject**: `Your WhatsWhere sign-in link`

### 3. `reset-password.html`
- **Purpose**: Password reset functionality
- **Trigger**: When users request password reset
- **Expiry**: 1 hour
- **Subject**: `Reset your WhatsWhere password`

### 4. `change-email.html`
- **Purpose**: Confirm new email address
- **Trigger**: When users change their email address
- **Expiry**: 24 hours
- **Subject**: `Confirm your new email address`

### 5. `invite-user.html`
- **Purpose**: Invite new users to join the platform
- **Trigger**: When team members invite colleagues or admin invites users
- **Expiry**: 7 days
- **Subject**: `You're invited to What's Where`

### 6. `reauthentication.html`
- **Purpose**: Verify identity for security-sensitive operations
- **Trigger**: Sign-in from new device, suspicious activity, or sensitive account changes
- **Expiry**: 15 minutes
- **Subject**: `Confirm your identity - What's Where`

## Brand Compliance

All templates adhere to the WhatsWhere brand guidelines:

- **Colours**: Rich Black (#050000), Light Platinum (#e8e8e8), Light Purple (#b88af4), Dusty Blue (#9bb1d6), Electric Green (#6bff25)
- **Typography**: Raleway Medium for headings, Open Sans for body text
- **Gradients**: Primary brand gradient for CTA buttons
- **Layout**: 12px border radius, proper spacing, elevated backgrounds
- **Accessibility**: AAA contrast ratios maintained

## Implementation Steps

### 1. Upload Logo
Host your logo at a public URL and update the image source in all templates:
```html
<img src="https://your-domain.com/logos/gradient-cropped.png" alt="WhatsWhere Logo" width="120" height="auto">
```

### 2. Configure in Supabase
1. Go to your Supabase Dashboard
2. Navigate to **Authentication** → **Email Templates**
3. Copy and paste each HTML template into the respective section:
   - Confirm signup → `confirm-signup.html`
   - Magic Link → `magic-link.html`
   - Reset Password → `reset-password.html`
   - Change Email → `change-email.html`
   - Invite User → `invite-user.html`
   - Reauthentication → `reauthentication.html`

### 3. Set Up Redirect URLs
In Supabase Dashboard → **Authentication** → **URL Configuration**:

**Site URL**: `https://www.whatswhere.com`

**Redirect URLs**:
```
http://localhost:3000
http://localhost:3000/auth/callback
https://www.whatswhere.com
https://www.whatswhere.com/auth/callback
https://app.whatswhere.com
https://app.whatswhere.com/auth/callback
```

### 4. Test Implementation
Create test accounts to verify:
- Email templates display correctly
- Brand styling is consistent
- Links work properly
- Redirect URLs function correctly

## Template Variables

Supabase provides these variables for use in templates:

- `{{ .ConfirmationURL }}` - The action link (verify email, reset password, etc.)
- `{{ .Email }}` - User's email address
- `{{ .SiteURL }}` - Your site URL from Supabase configuration

## Email Deliverability

For production, configure custom SMTP in Supabase Dashboard → **Settings** → **Auth** for better deliverability and branding.

## Support

If you need to update these templates, ensure they maintain:
- Brand colour compliance
- Accessibility standards (AAA contrast)
- Mobile responsiveness
- Cross-email-client compatibility