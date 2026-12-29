# Part 4: Feature Identification

## Candidate verbs from the scenario
open app, search items, filter results, report lost item, record found item, send message, receive email, reply, describe hidden detail, check claim, hand over keys, mark as returned

## Removed or merged
| Candidate | Reason |
|---|---|
| Open app | Not a distinct feature |
| Filter results | Merged with search |
| Reply | Merged with messaging |
| Check claim | A human decision, supported by the hidden detail |
| Hand over keys | Happens outside the system |

## Added from the vision and domain knowledge
User login (needed to know who wrote a report) and report moderation (needed to remove spam).

## Final feature list
| Feature | Description | Source |
|---|---|---|
| User login | Users sign in with an email address. | Domain |
| Lost item report | Users submit details of an item they lost. | Scenario |
| Found item report | Users submit details of an item they found. | Scenario |
| Search and filter | Users find reports by keyword, category and location. | Scenario |
| Private messaging | Users contact a report's author inside the app. | Scenario |
| Hidden detail | The report author stores a detail that the public cannot see. | Scenario |
| Email notification | Users get an email when they receive a message. | Scenario |
| Return status | The report author or staff mark an item as returned. | Scenario |
| Report moderation | Staff remove spam or inappropriate reports. | Domain |

Note: some features rely on shared data (for example, messaging needs login), so they are not fully independent in the technical sense.
