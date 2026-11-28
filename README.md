# Meridies Events Calendar Feed (Unofficial)

A subscribable iCalendar (.ics) feed of events from the
[Kingdom of Meridies events calendar](https://meridies.org/events/).

**This is a personal project. It is not affiliated with or endorsed by the Kingdom of Meridies or SCA, Inc.**
Always confirm dates, locations and cancellations on the official site before traveling.

## Subscribe

    https://pws-d2d.github.io/meridies-calendar/meridies.ics

In the Tuta desktop or mobile app, add a calendar **From URL** and paste the address above.
Other apps that support calendar subscriptions should be able to use the same address.

## How it works

A GitHub Actions workflow runs daily. It reads the public event list, combines the site's
per-event iCal files into one feed, and publishes it with GitHub Pages.

- Upcoming events mirror the site, including any duplicates. Events removed before they occur are removed here.
- Past events stay in the feed once captured.
- If the site cannot be read completely, the last published feed stays in place.
- Calendar apps refresh on their own schedule, so changes may take a while to appear.

## Maintenance

- Run by hand: **Actions > Sync Meridies calendar > Run workflow**
- If GitHub disables the schedule for inactivity, re-enable it on the same page.

## Corrections

Event details come from meridies.org. Please send event corrections to the Kingdom, not this repository.
