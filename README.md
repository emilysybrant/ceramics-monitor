# Evanston Art Center ceramics page-change monitor

Checks the Evanston Art Center ceramics department page every 20 minutes via cron-job.org. It compares the page's visible text and links with the previous successful snapshot and emails the configured recipients when that content changes. It does not depend on a season name or keyword.

Page monitored: https://www.evanstonartcenter.org/school/dept/adult-classes-department/ceramics

## Notifications

The GitHub Actions workflow uses these repository secrets:

- `RESEND_API_KEY`
- `RESEND_FROM_EMAIL`
- `NOTIFY_EMAIL`
- `NOTIFY_EMAIL_2` (optional)

A page version triggers one alert. The new snapshot is saved only after the page check and any required notification step succeed, so a failed email does not silently consume the change.

## Scheduling

cron-job.org is the sole scheduler. It should call the GitHub Actions `workflow_dispatch` endpoint every 20 minutes and explicitly pass `test_email: false`. GitHub Actions does not have a built-in cron schedule for this workflow.

## First run and catch-up

The first production run establishes a baseline without treating the entire existing page as a change. To send a one-time catch-up notification for the page as it currently exists, manually run the workflow with `test_email: false` and `catch_up: true`. Subsequent scheduled runs should omit `catch_up` (or pass false).
