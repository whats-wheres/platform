# Frontend Development Tasks

## Priority Tasks

### 1. Real-Time Community Activity Feed
**Status:** Not implemented (removed fake data implementation)
**Priority:** Medium
**Estimated Effort:** 2-3 days

#### Description
Implement a genuine real-time community activity feed showing actual user interactions with the platform.

#### Requirements
- **Real Data Only**: No mock or fake data
- **Real-Time Updates**: Live updates using WebSockets or Server-Sent Events
- **User Privacy**: Anonymised user identifiers (e.g., "User A", "Research Team")
- **Authentic Activities**: Only show actual platform interactions
- **Performance**: Efficient updates without overwhelming the UI

#### Technical Implementation
1. **Backend API Endpoints**
   - `GET /api/activity/live/` - Real-time activity stream
   - `GET /api/activity/recent/` - Recent activity (fallback)
   - WebSocket endpoint for live updates

2. **Activity Types to Track**
   - Dataset downloads (with user permission)
   - Dataset views (aggregated, not individual)
   - New dataset additions
   - Search queries (anonymised popular terms)
   - Featured dataset interactions

3. **Frontend Component**
   - Real-time WebSocket connection
   - Graceful fallback to polling
   - Activity ticker/feed UI
   - Loading and error states
   - User privacy controls

4. **Data Privacy Compliance**
   - No personal information displayed
   - User consent for activity tracking
   - GDPR compliance for activity data
   - Option to opt-out of activity sharing

#### Success Criteria
- [ ] Only real user activities are displayed
- [ ] Real-time updates work reliably
- [ ] Performance impact is minimal
- [ ] User privacy is maintained
- [ ] Graceful handling of connection issues
- [ ] Mobile responsive design

#### Notes
- Consider implementing this only after sufficient user base for meaningful activity
- May need legal review for privacy compliance
- Alternative: Start with aggregated statistics rather than individual activities

---

## Future Enhancements

### 2. Advanced Search Filters
**Status:** Planned
**Priority:** High

#### Description
Enhanced filtering capabilities for dataset search and discovery.

### 3. Interactive Dataset Previews
**Status:** Planned  
**Priority:** Medium

#### Description
Rich previews with maps, charts, and sample data for datasets.

### 4. User Dashboard Improvements
**Status:** Planned
**Priority:** Medium

#### Description
Enhanced user account management and usage analytics.

---

## Completed Tasks

### ✅ Fixed Z-Index Layering Issues
**Completed:** Current
- Added proper z-index hierarchy for background animations
- Implemented semi-transparent backgrounds with backdrop blur
- Ensured animations are visible through component backgrounds

### ✅ Removed Misleading Components
**Completed:** Current  
- Removed ActivityTicker component with fake data
- Removed CommunityActivityFeed component with fake data
- Maintained authentic user experience