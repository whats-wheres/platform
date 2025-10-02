import React from 'react';

const TermsOfService = () => {
  return (
    <div className="min-h-screen bg-gray-50 py-12">
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="bg-white shadow-lg rounded-lg">
          <div className="px-8 py-12">
            <div className="mb-8">
              <h1 className="text-4xl font-bold text-gray-900 mb-4">Terms of Service</h1>
              <p className="text-lg text-gray-600">
                Last updated: {new Date().toLocaleDateString('en-US', { 
                  year: 'numeric', 
                  month: 'long', 
                  day: 'numeric' 
                })}
              </p>
            </div>

            <div className="prose prose-lg max-w-none">
              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">1. Agreement to Terms</h2>
                <p className="mb-4">
                  By accessing and using What's Where? (the "Service"), operated by Whats Where Ltd ("we," "us," or "our"), 
                  you agree to be bound by these Terms of Service ("Terms"). If you disagree with any part of these terms, 
                  then you may not access the Service.
                </p>
                <p className="mb-4">
                  Our Service provides access to geospatial datasets, mapping tools, and data analysis capabilities through 
                  our web platform and API services. These Terms apply to all users of the Service, including without 
                  limitation users who are browsers, vendors, customers, merchants, and contributors of content.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">2. Description of Service</h2>
                <p className="mb-4">
                  What's Where? is a geospatial data platform that provides:
                </p>
                <ul className="list-disc pl-6 mb-4">
                  <li>Access to curated geospatial datasets from multiple sources</li>
                  <li>Search and discovery tools for geographic data</li>
                  <li>Interactive mapping and visualization capabilities</li>
                  <li>API access for programmatic data retrieval</li>
                  <li>Data analysis and processing tools</li>
                </ul>
                <p className="mb-4">
                  We reserve the right to modify, suspend, or discontinue any aspect of the Service at any time, 
                  with or without notice.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">3. User Accounts and Registration</h2>
                <p className="mb-4">
                  To access certain features of our Service, you must register for an account. When you create an account, 
                  you must provide information that is accurate, complete, and current at all times.
                </p>
                <p className="mb-4">
                  You are responsible for safeguarding the password and API keys associated with your account and for all 
                  activities that occur under your account. You agree not to disclose your password or API keys to any 
                  third party.
                </p>
                <p className="mb-4">
                  We reserve the right to refuse service, terminate accounts, or remove or edit content in our sole discretion.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">4. API Usage and Rate Limits</h2>
                <p className="mb-4">
                  Our API services are subject to usage limits based on your subscription tier:
                </p>
                <ul className="list-disc pl-6 mb-4">
                  <li><strong>Free Tier:</strong> 100 API requests per month</li>
                  <li><strong>Pro Tier:</strong> Unlimited API requests with fair use policy</li>
                  <li><strong>Enterprise Tier:</strong> Custom limits as agreed in your contract</li>
                </ul>
                <p className="mb-4">
                  Excessive use that impacts service performance may result in temporary throttling or account suspension. 
                  You agree not to use automated systems to overwhelm our servers or attempt to circumvent rate limits.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">5. Data Licensing and Usage Rights</h2>
                <p className="mb-4">
                  The geospatial datasets available through our Service are subject to various licensing terms depending 
                  on the data source. By accessing data through our platform, you agree to:
                </p>
                <ul className="list-disc pl-6 mb-4">
                  <li>Comply with all applicable data licensing terms</li>
                  <li>Provide appropriate attribution when required</li>
                  <li>Not redistribute raw datasets without proper licensing</li>
                  <li>Use data in compliance with applicable laws and regulations</li>
                </ul>
                <p className="mb-4">
                  Certain datasets may have restrictions on commercial use, redistribution, or export. It is your 
                  responsibility to verify licensing terms before using any dataset.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">6. Export Control and Compliance</h2>
                <p className="mb-4">
                  Some geospatial data may be subject to export control laws and regulations. You acknowledge that you are 
                  responsible for compliance with all applicable export control laws, including but not limited to the 
                  Export Administration Regulations (EAR) and International Traffic in Arms Regulations (ITAR).
                </p>
                <p className="mb-4">
                  You represent and warrant that you are not located in, under the control of, or a national or resident 
                  of any country to which the United States has embargoed goods or services.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">7. Payment Terms and Billing</h2>
                <p className="mb-4">
                  Paid subscriptions are billed in advance on a monthly or annual basis. All fees are non-refundable 
                  except as required by law or as explicitly stated in our refund policy.
                </p>
                <p className="mb-4">
                  We use Stripe as our payment processor. By providing payment information, you authorize us to charge 
                  your payment method for all fees incurred under your account.
                </p>
                <p className="mb-4">
                  We reserve the right to change our pricing at any time. Price changes will be communicated with at 
                  least 30 days notice for existing subscribers.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">8. Intellectual Property Rights</h2>
                <p className="mb-4">
                  The Service and its original content, features, and functionality are owned by Whats Where Ltd and are 
                  protected by international copyright, trademark, patent, trade secret, and other intellectual property laws.
                </p>
                <p className="mb-4">
                  You may not modify, reproduce, distribute, create derivative works of, publicly display, publicly perform, 
                  republish, download, store, or transmit any of the material on our Service, except as permitted under these Terms.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">9. Privacy and Data Protection</h2>
                <p className="mb-4">
                  Your privacy is important to us. Our Privacy Policy explains how we collect, use, and protect your 
                  information when you use our Service. By using our Service, you agree to the collection and use of 
                  information in accordance with our Privacy Policy.
                </p>
                <p className="mb-4">
                  We implement appropriate technical and organizational measures to protect your personal data against 
                  unauthorized access, alteration, disclosure, or destruction.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">10. Prohibited Uses</h2>
                <p className="mb-4">You may not use our Service:</p>
                <ul className="list-disc pl-6 mb-4">
                  <li>For any unlawful purpose or to solicit others to perform unlawful acts</li>
                  <li>To violate any international, federal, provincial, or state regulations, rules, laws, or local ordinances</li>
                  <li>To infringe upon or violate our intellectual property rights or the intellectual property rights of others</li>
                  <li>To harass, abuse, insult, harm, defame, slander, disparage, intimidate, or discriminate</li>
                  <li>To submit false or misleading information</li>
                  <li>To interfere with or circumvent the security features of the Service</li>
                  <li>To attempt to reverse engineer or extract source code from our platform</li>
                </ul>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">11. Service Availability and Support</h2>
                <p className="mb-4">
                  We strive to maintain high service availability but do not guarantee uninterrupted access to our Service. 
                  Scheduled maintenance will be communicated in advance when possible.
                </p>
                <p className="mb-4">
                  Support is provided based on your subscription tier:
                </p>
                <ul className="list-disc pl-6 mb-4">
                  <li><strong>Free Tier:</strong> Community support through documentation and forums</li>
                  <li><strong>Pro Tier:</strong> Email support with 48-hour response time</li>
                  <li><strong>Enterprise Tier:</strong> Priority support with dedicated account management</li>
                </ul>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">12. Limitation of Liability</h2>
                <p className="mb-4">
                  In no event shall Whats Where Ltd, nor its directors, employees, partners, agents, suppliers, or affiliates, 
                  be liable for any indirect, incidental, special, consequential, or punitive damages, including without 
                  limitation, loss of profits, data, use, goodwill, or other intangible losses, resulting from your use of the Service.
                </p>
                <p className="mb-4">
                  Our total liability to you for all claims arising out of or relating to these Terms or your use of the 
                  Service shall not exceed the amount you paid us in the twelve (12) months preceding the claim.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">13. Disclaimer of Warranties</h2>
                <p className="mb-4">
                  The information on this Service is provided on an "as is" basis. To the fullest extent permitted by law, 
                  we exclude all representations, warranties, and conditions relating to our Service and the use of this Service.
                </p>
                <p className="mb-4">
                  We do not warrant the accuracy, completeness, or timeliness of geospatial data provided through our Service. 
                  Users should verify data accuracy before making critical decisions based on our datasets.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">14. Termination</h2>
                <p className="mb-4">
                  We may terminate or suspend your account and bar access to the Service immediately, without prior notice 
                  or liability, under our sole discretion, for any reason whatsoever, including without limitation if you 
                  breach the Terms.
                </p>
                <p className="mb-4">
                  Upon termination, your right to use the Service will cease immediately. If you wish to terminate your account, 
                  you may simply discontinue using the Service or contact us to request account deletion.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">15. Governing Law</h2>
                <p className="mb-4">
                  These Terms shall be interpreted and governed by the laws of England and Wales, without regard to its 
                  conflict of law provisions. Any disputes arising from these Terms will be subject to the exclusive 
                  jurisdiction of the courts of England and Wales.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">16. Changes to Terms</h2>
                <p className="mb-4">
                  We reserve the right, at our sole discretion, to modify or replace these Terms at any time. If a revision 
                  is material, we will provide at least 30 days notice prior to any new terms taking effect.
                </p>
                <p className="mb-4">
                  By continuing to access or use our Service after any revisions become effective, you agree to be bound 
                  by the revised terms.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-2xl font-semibold text-gray-900 mb-4">17. Contact Information</h2>
                <p className="mb-4">
                  If you have any questions about these Terms of Service, please contact us at:
                </p>
                <div className="bg-gray-50 p-4 rounded-lg">
                  <p><strong>Whats Where Ltd</strong></p>
                  <p>Email: legal@whats-where.com</p>
                  <p>Website: https://whatswhere.xyz</p>
                </div>
              </section>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TermsOfService;