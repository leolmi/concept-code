# Profile: National library network

Program: Library.

Users:
- about 6,000 Librarians in 1,200 branches, from PCs and terminals at the desk
- about 3 million Members, from the phone and from the web
- peaks of about 2,000 operations per second at the start of the school year

Data: about 15 million Copies, 40 million Loans a year, a history of 10 years.

Runs on: data centers certified for the public administration, in Italy.

Availability: 99.9% on a monthly basis; every branch must be able to record loans and
returns even with no connection for at least 8 hours, and realign afterwards.

Response times: 95% of the actions at the desk within 1 second.

Constraints:
- Librarians sign in with the digital identity of the public administration
- the Members sign in with the national digital identity
- accessibility according to the regulations for the public administration
- a phone app for the Members, besides the web

Imposed technologies:
- the data must reside on infrastructure qualified for the public administration

Bindings:
- Mail: the bulk sending service of the network, with notifications in the app too

Maintenance team: in-house team of developers with experience of distributed systems.

Norms: GDPR, guidelines for the public administration.

Priorities: reliability, then performance, then cost.

> Note: expected realization (indicative): services distributed by area, replicated
> database, desk clients that work offline and synchronize, mobile app.
> The Concept Code program is the same as in the profile "Neighborhood library": what changes is the
> technology. Working offline, however, lets two branches together exceed the
> limit of 5 loans: it is the open case C4 in Ideas, doubts, proposals, which the program
> will have to handle.
