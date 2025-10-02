// Test script to verify frontend search routing logic
console.log("Testing Location Detection Logic");

// Copy the isLikelyLocation function from HomePage.js
const isLikelyLocation = (query) => {
  const lowerQuery = query.toLowerCase();
  
  // UK postcode pattern (simplified)
  const postcodePattern = /^[A-Z]{1,2}[0-9][A-Z0-9]?\s?[0-9][A-Z]{2}$/i;
  if (postcodePattern.test(query.trim())) {
    return true;
  }
  
  // Common UK location names and patterns
  const locationKeywords = [
    // Major cities
    'london', 'manchester', 'birmingham', 'glasgow', 'edinburgh', 'cardiff', 'belfast',
    'liverpool', 'bristol', 'leeds', 'sheffield', 'nottingham', 'bradford', 'newcastle',
    'southampton', 'coventry', 'leicester', 'sunderland', 'portsmouth', 'plymouth',
    
    // Regions and countries
    'england', 'scotland', 'wales', 'northern ireland', 'uk', 'united kingdom', 'britain',
    'great britain', 'yorkshire', 'lancashire', 'devon', 'cornwall', 'kent', 'surrey',
    'essex', 'sussex', 'hampshire', 'dorset', 'somerset', 'gloucestershire', 'oxfordshire',
    
    // Common location suffixes
    'shire', 'borough', 'town', 'city', 'county', 'district'
  ];
  
  // Check if query matches location keywords
  if (locationKeywords.some(keyword => lowerQuery === keyword)) {
    return true;
  }
  
  // Check if query ends with location suffixes
  const locationSuffixes = ['shire', 'borough', 'town', 'city', 'county', 'district', 'upon', 'under', 'super'];
  if (locationSuffixes.some(suffix => lowerQuery.endsWith(' ' + suffix) || lowerQuery.endsWith(suffix))) {
    return true;
  }
  
  // If query is short and contains common UK place patterns
  if (query.length <= 20 && /^[a-zA-Z\s\-']+$/.test(query)) {
    // Check for typical UK place name patterns
    if (/upon|under|super|new |old |great |little |north |south |east |west |upper |lower /i.test(lowerQuery)) {
      return true;
    }
  }
  
  return false;
};

// Test cases
const testCases = [
  // Should be detected as locations
  { query: "London", expected: true, type: "Major city" },
  { query: "Manchester", expected: true, type: "Major city" },
  { query: "ME207LT", expected: true, type: "Postcode" },
  { query: "M1 1AA", expected: true, type: "Postcode with space" },
  { query: "Birmingham", expected: true, type: "Major city" },
  { query: "England", expected: true, type: "Country" },
  { query: "Yorkshire", expected: true, type: "County" },
  { query: "Newcastle upon Tyne", expected: true, type: "City with 'upon'" },
  { query: "Stratford-upon-Avon", expected: true, type: "City with 'upon'" },
  
  // Should NOT be detected as locations
  { query: "climate", expected: false, type: "Data type" },
  { query: "elevation", expected: false, type: "Data type" },
  { query: "satellite imagery", expected: false, type: "Dataset description" },
  { query: "road networks", expected: false, type: "Dataset description" },
  { query: "temperature data", expected: false, type: "Dataset description" },
];

console.log("Location Detection Test Results:");
console.log("=".repeat(50));

testCases.forEach(test => {
  const result = isLikelyLocation(test.query);
  const status = result === test.expected ? "✅ PASS" : "❌ FAIL";
  console.log(`${status} "${test.query}" (${test.type})`);
  console.log(`    Expected: ${test.expected ? 'location' : 'text'}, Got: ${result ? 'location' : 'text'}`);
  
  if (result !== test.expected) {
    console.log(`    🚨 This will route to: ${result ? '?location=' : '?q='}${test.query}`);
  } else {
    console.log(`    ✓ Will route to: ${result ? '?location=' : '?q='}${test.query}`);
  }
  console.log();
});

console.log("If all tests pass, frontend searches should now work correctly!");

// Simulate the routing logic
console.log("\nExpected URL Generation:");
console.log("- 'London' search → /explore?location=London");
console.log("- 'Manchester' search → /explore?location=Manchester"); 
console.log("- 'climate' search → /explore?q=climate");
console.log("- 'ME207LT' search → /explore?location=ME207LT");