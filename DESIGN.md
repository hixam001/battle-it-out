# Battle It Out visual direction

Initial implementation direction for CN-028, 2026-11-26. This is an engineering
choice for review, not approved event branding or evidence of a launched event.

The public page uses a dark navy strategy arena, condensed bold headings,
lime/coral team colors, lavender accents and a quiet monospace supporting voice.
The arena illustration is explicitly labeled. The page progresses from the
competition idea to the upload/trial/round flow, practical rules and account
access. No event dates, sponsors, testimonials or participation metrics are
invented. Battlecode attribution does not imply endorsement.

The private console uses the same color system in a light workspace and dark
navigation rail. Match room, analytics, submissions, disputes and Admin
operations are separate tasks. The dashboard brings deadline and tournament
notices together. The inbox uses text and color to distinguish read state and
places email controls in a separate panel. Navigation and forms remain usable on mobile;
wide data tables scroll within their panels rather than overflowing the page.
Each scrolling table sits in a named region that takes keyboard focus (CN-160).
Canvas boards have a descriptive accessible label and score counters remain
available as text. The match room offers a text snapshot with robot positions,
health and carried cheese. The tile form reads terrain and occupants at a
chosen coordinate. Readers choose when to refresh the snapshot. A refresh lists
what changed since the last one in sentences (CN-218). It compares two states,
so a robot that moved and returned between them is not reported; a round-by-round
event account and formal assistive technology acceptance remain open.

Typography uses DM Sans, Barlow Condensed and IBM Plex Mono from Google Fonts,
with local system fallbacks. Controls have labels, visible focus states and
keyboard access; errors/statuses use live regions. Console labels use the
muted-text token for sufficient contrast, the mobile sign-out target has a
24-pixel minimum height, and the Operations incidents table has a keyboard
focus target (CN-119). Source/protocol details do
not appear in public workflows except upload constraints that affect participant
choices. The initial UI is browser-tested, not a formal accessibility audit.

Sign-in, registration and email verification share one narrow dark card. Each
page has one heading and one primary action, and a finished form is replaced by
its outcome with focus on the new heading.

The console and public page let keyboard users skip directly to main content.
Direct links to restricted screens explain the required access and offer a
dashboard link. API error messages can include the server request ID for support.
