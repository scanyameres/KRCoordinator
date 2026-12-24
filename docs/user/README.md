# Help for users

Everything a volunteer needs to start with KRCoordinator, the Kulturraum's
email assistant, in three levels of detail. The pages are plain HTML: open
[index.html](index.html) in a browser, or press **Help** in the running app.
GitHub shows HTML files as code, so the pictures and PDFs are linked here.

## 1 minute: watch

Two animated films without sound.

| The idea in one minute | The journey of an email |
|---|---|
| [![Stills of the film](video/intro_explainer_frames.png)](video/intro_explainer.mp4) | [![Stills of the film](video/intro_comic_frames.png)](video/intro_comic.mp4) |
| [intro_explainer.mp4](video/intro_explainer.mp4) (64 s) | [intro_comic.mp4](video/intro_comic.mp4) (50 s) |

Each film is an HTML animation (`video/*.html`) rendered to MP4, so a text
or a scene can be changed and the film rendered again.

## 1 page: read at a glance

| | Page | For |
|---|---|---|
| [![](onepagers/B_journey.png)](onepagers/B_journey.pdf) | **The journey of an email** ([PDF](onepagers/B_journey.pdf)) | The idea, as a comic strip |
| [![](onepagers/A_screen_tour.png)](onepagers/A_screen_tour.pdf) | **The screen in one page** ([PDF](onepagers/A_screen_tour.pdf)) | The real screen with numbered marks |
| [![](onepagers/C_cheatsheet.png)](onepagers/C_cheatsheet.pdf) | **Cheat sheet** ([PDF](onepagers/C_cheatsheet.pdf)) | Steps, colours and buttons, to pin next to the computer |
| [![](onepagers/D_for_other_organisations.png)](onepagers/D_for_other_organisations.pdf) | **For other organisations** ([PDF](onepagers/D_for_other_organisations.pdf)) | What such an assistant could do for another venue or club |

## 15 minutes: the user guide

[guide/index.html](guide/index.html) is a web page with real screenshots:
the screen, an email in five steps, three examples (a repair café from the
first email to the calendar, a quick question, an email that needs no
answer) and a reference.

![The screen while a draft waits for review](guide/img/09_overlap_review.png)

The older text versions are still here: [Pitch.md](Pitch.md) (one page),
[Overview.md](Overview.md) and [UserGuide.md](UserGuide.md) (all twelve
example emails, without pictures).

## Changing the help

- **Texts:** edit the HTML file; the look of the guide is in `guide/guide.css`.
- **Screenshots:** they were taken from the app with the invented emails and
  the local calendar. Repeat the steps of a chapter and replace the picture
  in `guide/img/` under the same name.
- **PDFs and PNGs of the one-page overviews:** open the HTML page in the
  browser and print it to PDF (background graphics on).
