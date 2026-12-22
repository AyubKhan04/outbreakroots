# The website

One page, run by Streamlit. Streamlit works out the numbers and runs the search.
The page itself is a custom component built with React.

```
pip install -r web/requirements.txt
streamlit run web/app.py
```

## Publish it for free

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with the GitHub account that owns this repository.
2. Choose **Create app**, then deploy from GitHub.
3. Repository `AyubKhan04/outbreakroots`, branch `main`, main file `web/app.py`.
4. Under advanced settings choose Python 3.13. No secrets are needed.

The app sleeps after 12 hours without visitors and wakes when someone opens it.
The first search after that is slow, because the search model (83 MB) is downloaded again.

## Change the design

The source is in `frontend/src`. Build it again after a change:

```
cd web/frontend
npm install
npm run build
```

This writes `web/assets/site.js` and `web/assets/site.css`, which are kept in the
repository so that Streamlit does not need Node.

## What it is made with

| Part | Used for | Licence |
|---|---|---|
| [GSAP](https://gsap.com) | Dots and text that move with the scroll | Free standard licence |
| [Lenis](https://lenis.darkroom.engineering) | Smooth scrolling | MIT |
| [React Bits](https://reactbits.dev) | Headline (SplitText) and list of places (FlowingMenu) | MIT with Commons Clause: fine in a website, not for resale as components |
| [Partition Bar](https://21st.dev/@8starlabs/components/partition-bar) from 21st.dev | Bar of laboratory results | MIT |
| [Archivo](https://fonts.google.com/specimen/Archivo) | Font | SIL Open Font Licence |

## Where the numbers come from

`site_data.py` works everything out from `data/`. The places and events are found
by keywords in the comments. They are not the AI labels, which are not measured yet.
Some headings state a finding in fixed words, and a test fails if new data makes
one of them wrong.
