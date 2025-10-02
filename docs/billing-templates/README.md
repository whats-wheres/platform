# Billing Templates for What's Where

This directory contains brand-compliant billing and subscription templates for integrating with Stripe payment processing.

## Templates Included

### 1. `subscription-checkout.html`
- **Purpose**: Subscription purchase page for the Starter Plan
- **Usage**: Main checkout flow for new subscriptions
- **Features**:
  - Brand-compliant design with What's Where colour scheme
  - Responsive layout for mobile and desktop
  - Plan features and pricing display
  - Secure Stripe integration form
- **Endpoints**: POST to `/create-checkout-session`

### 2. `checkout-success.html`
- **Purpose**: Confirmation page after successful subscription
- **Usage**: Redirect destination after successful Stripe checkout
- **Features**:
  - Success confirmation with animated icon
  - Subscription summary and next steps
  - Links to dashboard and documentation
  - Billing management portal access
- **JavaScript**: Auto-populates session ID from URL parameters

### 3. `checkout-cancelled.html`
- **Purpose**: Page shown when checkout is cancelled
- **Usage**: Redirect destination when users cancel checkout
- **Features**:
  - Friendly cancellation message
  - Common cancellation reasons
  - Alternative actions and support information
  - No negative messaging - encouraging return

## Brand Compliance

All templates adhere to the What's Where brand guidelines:

- **Colours**:
  - Rich Black (#050000) - Primary background
  - Light Platinum (#e8e8e8) - Primary text
  - Light Purple (#b88af4) - Secondary accent
  - Dusty Blue (#9bb1d6) - Tertiary accent
  - Electric Green (#6bff25) - Success/CTA colour

- **Typography**:
  - Raleway Medium (font-weight: 500) for headings
  - Open Sans for body text and buttons

- **Layout Features**:
  - 12px border radius on all elements
  - Gradient backgrounds for CTAs and brand elements
  - Elevated card designs with subtle borders
  - Consistent spacing and padding

- **Accessibility**:
  - AAA contrast ratios maintained throughout
  - Semantic HTML structure
  - Focus states for interactive elements

## Stripe Integration Setup

### 1. Stripe Configuration

In your Stripe Dashboard:

1. **Products & Prices**:
   - Create product: "Starter Plan"
   - Set price: £20.00 GBP monthly recurring
   - Note the Price Lookup Key for template configuration

2. **Checkout Sessions**:
   ```javascript
   const session = await stripe.checkout.sessions.create({
     payment_method_types: ['card'],
     line_items: [{
       price_data: {
         currency: 'gbp',
         product_data: {
           name: 'Starter Plan',
         },
         unit_amount: 2000, // £20.00 in pence
         recurring: {
           interval: 'month',
         },
       },
       quantity: 1,
     }],
     mode: 'subscription',
     success_url: 'https://your-domain.com/checkout-success.html?session_id={CHECKOUT_SESSION_ID}',
     cancel_url: 'https://your-domain.com/checkout-cancelled.html',
   });
   ```

3. **Customer Portal**:
   Enable Stripe Customer Portal for billing management

### 2. Backend Implementation

#### Required Endpoints:

**POST `/create-checkout-session`**:
```javascript
app.post('/create-checkout-session', async (req, res) => {
  const { lookup_key } = req.body;

  try {
    const prices = await stripe.prices.list({
      lookup_keys: [lookup_key],
      expand: ['data.product']
    });

    const session = await stripe.checkout.sessions.create({
      billing_address_collection: 'auto',
      line_items: [
        {
          price: prices.data[0].id,
          quantity: 1,
        },
      ],
      mode: 'subscription',
      success_url: `${YOUR_DOMAIN}/checkout-success.html?session_id={CHECKOUT_SESSION_ID}`,
      cancel_url: `${YOUR_DOMAIN}/checkout-cancelled.html`,
    });

    res.redirect(303, session.url);
  } catch (error) {
    console.error('Error creating checkout session:', error);
    res.status(500).send('Internal Server Error');
  }
});
```

**POST `/create-portal-session`**:
```javascript
app.post('/create-portal-session', async (req, res) => {
  const { session_id } = req.body;

  try {
    const checkoutSession = await stripe.checkout.sessions.retrieve(session_id);

    const portalSession = await stripe.billingPortal.sessions.create({
      customer: checkoutSession.customer,
      return_url: `${YOUR_DOMAIN}/dashboard`,
    });

    res.redirect(303, portalSession.url);
  } catch (error) {
    console.error('Error creating portal session:', error);
    res.status(500).send('Internal Server Error');
  }
});
```

### 3. Template Configuration

Update the templates with your specific values:

1. **subscription-checkout.html**:
   - Replace `{{PRICE_LOOKUP_KEY}}` with your Stripe price lookup key
   - Update form action URL if needed
   - Modify plan features as appropriate

2. **checkout-success.html**:
   - Update dashboard and documentation URLs
   - Modify success messaging if needed
   - Ensure portal session endpoint matches your backend

3. **checkout-cancelled.html**:
   - Update pricing page and contact URLs
   - Customise messaging for your specific use case

### 4. URL Configuration

Set up the following routes in your application:

- `/pricing` - Main pricing page with checkout template
- `/checkout-success.html` - Success page after payment
- `/checkout-cancelled.html` - Cancellation page
- `/create-checkout-session` - Backend endpoint for Stripe checkout
- `/create-portal-session` - Backend endpoint for billing portal

### 5. Security Considerations

- **HTTPS**: Always serve billing pages over HTTPS
- **CSRF Protection**: Implement CSRF tokens for form submissions
- **Input Validation**: Validate all form inputs on the backend
- **Rate Limiting**: Implement rate limiting on checkout endpoints
- **Error Handling**: Provide user-friendly error messages
- **Logging**: Log checkout attempts and errors for monitoring

### 6. Testing

#### Test Cards for Development:
- **Successful payment**: 4242 4242 4242 4242
- **Declined payment**: 4000 0000 0000 0002
- **Authentication required**: 4000 0027 6000 3184

#### Test Scenarios:
1. Complete subscription flow
2. Cancelled checkout flow
3. Session expiry handling
4. Portal access from success page
5. Mobile responsiveness
6. Accessibility compliance

### 7. Webhooks

Implement Stripe webhooks to handle:

```javascript
// Handle successful subscriptions
app.post('/webhook', express.raw({type: 'application/json'}), (req, res) => {
  const event = stripe.webhooks.constructEvent(req.body, sig, endpointSecret);

  switch (event.type) {
    case 'customer.subscription.created':
      // Handle new subscription
      break;
    case 'customer.subscription.deleted':
      // Handle subscription cancellation
      break;
    case 'invoice.payment_succeeded':
      // Handle successful payment
      break;
    case 'invoice.payment_failed':
      // Handle failed payment
      break;
    default:
      console.log(`Unhandled event type ${event.type}`);
  }

  res.status(200).end();
});
```

## Customisation

### Adding New Plans

To add additional subscription plans:

1. Create new pricing sections in `subscription-checkout.html`
2. Update the product display and features list
3. Add plan-specific lookup keys
4. Modify success messaging accordingly

### Branding Updates

To update branding:

1. Replace colour variables in CSS
2. Update logo URLs and brand title
3. Modify typography if needed
4. Ensure accessibility compliance is maintained

### International Support

For multi-currency support:

1. Configure currency in Stripe prices
2. Update price displays in templates
3. Add currency symbols and formatting
4. Consider localisation for messaging

## Support

For implementation questions:

- **Technical Issues**: Contact development team
- **Stripe Integration**: Refer to [Stripe Documentation](https://stripe.com/docs)
- **Brand Guidelines**: Ensure compliance with What's Where design system
- **Accessibility**: Test with screen readers and keyboard navigation

## File Structure

```
docs/billing-templates/
├── README.md                    # This file
├── subscription-checkout.html   # Main checkout page
├── checkout-success.html       # Success confirmation
└── checkout-cancelled.html     # Cancellation page
```

All templates are self-contained HTML files with embedded CSS and minimal JavaScript for optimal performance and easy deployment.