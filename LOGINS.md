# Logins and things to check

Website: http://127.0.0.1:5000  (start with run.bat)

## Passwords
- **Every student account:** `student123`
- **Admin:** username `admin`, password `admin123` ("Admin sign in" link in the footer)
- **Students:** sign in with username or email. Username = the email part before the @ (nusrat@example.com -> `nusrat`)
- **Database (phpMyAdmin):** user `root`, empty password (default XAMPP)

## Best accounts for testing each feature

| Email (username = part before @) | Why it is useful |
| --- | --- |
| nusrat@example.com | Masters student with a Draft application (Northbridge award) that is missing documents. Eligible for it. Has a reminder due today. |
| arif@example.com | Undergraduate, no applications. Fails the Northbridge eligibility check (low GPA, wrong level, low IELTS). Good for apply, upload and submit from scratch. |
| meera@example.com | PhD student with an Under Review application, a review and a wishlist entry. |
| lucas@example.com | Application Accepted. |
| aiko@example.com | Application Rejected. |
| chidi@example.com | Application Withdrawn (try Reopen). |
| tanvir@example.com | Two applications, Draft and Submitted. |
| fatima@example.com | Undergraduate, registered for the full webinar. |
| grace@example.com | Student with no applications, only a saved scholarship. |
| pedro.novak20@example.com | Has both an Accepted and a Rejected application. |
| noor.ibrahim16@example.com | PhD with a Draft and an Under Review application. |
| (student 53, 58, 62) | Each has 4 applications. Look up the email in the table below. |
| (student 57) | Has the most wishlist entries (6). |

## Things to try
- **Closed scholarships** (cannot apply, shown as Closed), ids: 6,13,21,23,25,28,32,35,37
- **Full events** (registration refused), ids: 7
- **Past events:** Events page, choose "Past".
- **Eligibility:** log in as arif, open scholarship 1, press "Check my eligibility", then log in as nusrat and do the same.
- **Admin:** sign in, open Applications, verify a document, change a status, then log in as that student to see the history. Also try adding a scholarship, an event and a news item.

## All student accounts

Password for every row is `student123`.

| ID | Name | Email | Level | Country | Applications | Saved | Application statuses |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Nusrat Jahan | nusrat@example.com | Masters | Bangladesh | 1 | 2 | Draft |
| 2 | Arif Hossain | arif@example.com | Undergraduate | Bangladesh | 0 | 3 | - |
| 3 | Meera Nair | meera@example.com | PhD | India | 1 | 2 | Under Review |
| 4 | Tanvir Ahmed | tanvir@example.com | Masters | Bangladesh | 2 | 2 | Draft, Submitted |
| 5 | Priya Sharma | priya@example.com | Masters | India | 1 | 2 | Under Review |
| 6 | Lucas Oliveira | lucas@example.com | Masters | Brazil | 1 | 1 | Accepted |
| 7 | Aiko Tanaka | aiko@example.com | Masters | Japan | 1 | 1 | Rejected |
| 8 | Samuel Mensah | samuel@example.com | Undergraduate | Ghana | 1 | 1 | Draft |
| 9 | Chidi Okafor | chidi@example.com | Masters | Nigeria | 1 | 1 | Withdrawn |
| 10 | Fatima Rahman | fatima@example.com | Undergraduate | Bangladesh | 1 | 1 | Submitted |
| 11 | Elena Petrova | elena@example.com | Masters | Bulgaria | 1 | 1 | Draft |
| 12 | Omar Haddad | omar@example.com | PhD | Jordan | 1 | 1 | Under Review |
| 13 | Sofia Marino | sofia@example.com | Undergraduate | Italy | 1 | 1 | Accepted |
| 14 | Minh Tran | minh@example.com | PhD | Vietnam | 1 | 1 | Submitted |
| 15 | Grace Kim | grace@example.com | Masters | South Korea | 0 | 1 | - |
| 16 | Noor Ibrahim | noor.ibrahim16@example.com | PhD | Chile | 2 | 1 | Draft, Under Review |
| 17 | Sven Bergström | sven.bergstrm17@example.com | Undergraduate | India | 2 | 4 | Under Review |
| 18 | Sara Silva | sara.silva18@example.com | Undergraduate | Chile | 2 | 2 | Under Review, Withdrawn |
| 19 | Ayesha Ibrahim | ayesha.ibrahim19@example.com | PhD | Kazakhstan | 1 | 0 | Rejected |
| 20 | Pedro Novak | pedro.novak20@example.com | Undergraduate | Chile | 2 | 3 | Accepted, Rejected |
| 21 | Yuki Amoah | yuki.amoah21@example.com | Undergraduate | Vietnam | 0 | 2 | - |
| 22 | Daniel Moreau | daniel.moreau22@example.com | Masters | Jordan | 1 | 0 | Accepted |
| 23 | Olivia Haddad | olivia.haddad23@example.com | PhD | Jordan | 1 | 4 | Under Review |
| 24 | Daniel Abdi | daniel.abdi24@example.com | Masters | Kazakhstan | 2 | 4 | Draft, Submitted |
| 25 | Zoë Fofana | zo.fofana25@example.com | Masters | Chile | 2 | 2 | Accepted |
| 26 | Olivia Müller | olivia.mller26@example.com | Undergraduate | Kazakhstan | 1 | 0 | Under Review |
| 27 | Minho Andersson | minho.andersson27@example.com | Masters | Sri Lanka | 2 | 1 | Submitted, Under Review |
| 28 | Åke Rossi | ke.rossi28@example.com | PhD | Egypt | 1 | 1 | Submitted |
| 29 | Anwar Das | anwar.das29@example.com | PhD | Poland | 1 | 2 | Rejected |
| 30 | Isabel Khan | isabel.khan30@example.com | Masters | Egypt | 3 | 2 | Under Review, Withdrawn |
| 31 | Lucía Chowdhury | luca.chowdhury31@example.com | PhD | Ghana | 3 | 1 | Submitted, Rejected |
| 32 | Anwar Fofana | anwar.fofana32@example.com | Undergraduate | Turkey | 3 | 1 | Submitted, Rejected |
| 33 | Sara Hassan | sara.hassan33@example.com | PhD | Pakistan | 0 | 4 | - |
| 34 | Omid Silva | omid.silva34@example.com | PhD | Egypt | 2 | 2 | Under Review |
| 35 | Leila Fofana | leila.fofana35@example.com | Masters | Philippines | 3 | 1 | Draft, Submitted, Under Review |
| 36 | Liam Demir | liam.demir36@example.com | Masters | India | 0 | 1 | - |
| 37 | Arjun Sato | arjun.sato37@example.com | Masters | Pakistan | 0 | 2 | - |
| 38 | Tara Abdi | tara.abdi38@example.com | PhD | Poland | 3 | 0 | Under Review, Rejected |
| 39 | Ingrid Amoah | ingrid.amoah39@example.com | Undergraduate | Ghana | 2 | 1 | Draft, Withdrawn |
| 40 | Yusuf Das | yusuf.das40@example.com | Masters | Brazil | 3 | 3 | Draft, Submitted, Under Review |
| 41 | Ayesha Demir | ayesha.demir41@example.com | Undergraduate | Nigeria | 0 | 4 | - |
| 42 | Hana Osei | hana.osei42@example.com | Masters | Turkey | 3 | 2 | Draft, Submitted, Under Review |
| 43 | Kofi Reyes | kofi.reyes43@example.com | Undergraduate | Philippines | 0 | 2 | - |
| 44 | Isabel Park | isabel.park44@example.com | Undergraduate | Pakistan | 3 | 0 | Draft, Accepted, Rejected |
| 45 | Anika Novak | anika.novak45@example.com | PhD | Brazil | 1 | 0 | Accepted |
| 46 | Dalia Lopez | dalia.lopez46@example.com | Masters | Sri Lanka | 3 | 2 | Draft, Rejected, Withdrawn |
| 47 | Sara Sato | sara.sato47@example.com | Undergraduate | Pakistan | 2 | 2 | Draft, Rejected |
| 48 | Kofi Khan | kofi.khan48@example.com | Undergraduate | Pakistan | 0 | 1 | - |
| 49 | Esther Yilmaz | esther.yilmaz49@example.com | PhD | Kazakhstan | 1 | 2 | Rejected |
| 50 | Ingrid Rossi | ingrid.rossi50@example.com | Undergraduate | Philippines | 2 | 1 | Submitted |
| 51 | Lucía Hassan | luca.hassan51@example.com | Masters | Jordan | 3 | 4 | Submitted, Under Review |
| 52 | Mateo Fofana | mateo.fofana52@example.com | PhD | Ghana | 1 | 2 | Rejected |
| 53 | Kofi Silva | kofi.silva53@example.com | Masters | Bangladesh | 4 | 5 | Draft, Submitted, Rejected |
| 54 | Maya Haddad | maya.haddad54@example.com | Undergraduate | Philippines | 3 | 2 | Under Review, Accepted, Withdrawn |
| 55 | Bilal Müller | bilal.mller55@example.com | Undergraduate | Bangladesh | 0 | 0 | - |
| 56 | Dalia Haddad | dalia.haddad56@example.com | Undergraduate | Turkey | 0 | 3 | - |
| 57 | Omid Haddad | omid.haddad57@example.com | PhD | Mexico | 1 | 6 | Rejected |
| 58 | Chloe Das | chloe.das58@example.com | Undergraduate | Indonesia | 4 | 0 | Submitted, Accepted, Rejected |
| 59 | Isabel Demir | isabel.demir59@example.com | Undergraduate | Jordan | 2 | 0 | Submitted, Rejected |
| 60 | Sara Andersson | sara.andersson60@example.com | Masters | Sri Lanka | 3 | 0 | Draft, Submitted, Accepted |
| 61 | Ivan Osei | ivan.osei61@example.com | Masters | Chile | 2 | 1 | Under Review, Accepted |
| 62 | Hana Osei | hana.osei62@example.com | Masters | Egypt | 4 | 1 | Draft, Submitted, Accepted |
| 63 | Pedro Mukherjee | pedro.mukherjee63@example.com | PhD | Mexico | 1 | 2 | Submitted |
| 64 | Åke Park | ke.park64@example.com | Masters | Nigeria | 0 | 3 | - |
| 65 | Noor Andersson | noor.andersson65@example.com | PhD | Egypt | 0 | 1 | - |
