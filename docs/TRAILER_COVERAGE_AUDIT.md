# Trailer coverage audit

Generated 2026-12-18 13:22 UTC by backend/scripts/resolve_media.py

**Note:** this audit was produced on 2026-12-18 with a real TMDB key. Its results are the source of `data/media_snapshot.json`, which is what a fresh clone (no key) serves. Re-running `backend/scripts/resolve_media.py` without a key reports the snapshot figures; with a key it refreshes live.

**Mode:** LIVE: keys present, results fetched from TMDB (OMDb not configured: no IMDb / Rotten Tomatoes ratings)

| Metric | Count | % |
|---|---|---|
| Films | 105 | 100 |
| Official YouTube trailer found | 96 | 91% |
| Any trailer/teaser found | 104 | 99% |
| Embeddable (youtube-nocookie) | 104 | 99% |

'Embed verifiable' means a YouTube key was returned by TMDB; whether a specific video allows embedding is only known by the browser at play time, in which case the UI falls back to the official external watch link. Nothing is downloaded or scraped.

| id | title | poster? | official trailer? | embed verifiable? | external fallback | source |
|---|---|---|---|---|---|---|
| inception-2010 | Inception | yes | yes | yes | https://www.youtube.com/watch?v=JE9z-gy4De4 | TMDB /movie/{id}/videos |
| interstellar-2014 | Interstellar | yes | yes | yes | https://www.youtube.com/watch?v=LY19rHKAaAg | TMDB /movie/{id}/videos |
| the-matrix-1999 | The Matrix | yes | yes | yes | https://www.youtube.com/watch?v=FVI84Dfx2-I | TMDB /movie/{id}/videos |
| toy-story-1995 | Toy Story | yes | yes | yes | https://www.youtube.com/watch?v=CxwTLktovTU | TMDB /movie/{id}/videos |
| finding-nemo-2003 | Finding Nemo | yes | yes | yes | https://www.youtube.com/watch?v=SPHfeNgogVs | TMDB /movie/{id}/videos |
| the-shawshank-redemption-1994 | The Shawshank Redemption | yes | yes | yes | https://www.youtube.com/watch?v=PLl99DlL6b4 | TMDB /movie/{id}/videos |
| the-godfather-1972 | The Godfather | yes | yes | yes | https://www.youtube.com/watch?v=Ew9ngL1GZvs | TMDB /movie/{id}/videos |
| the-dark-knight-2008 | The Dark Knight | yes | yes | yes | https://www.youtube.com/watch?v=LDG9bisJEaI | TMDB /movie/{id}/videos |
| forrest-gump-1994 | Forrest Gump | yes | yes | yes | https://www.youtube.com/watch?v=Mj9IA9tTfio | TMDB /movie/{id}/videos |
| parasite-2019 | Parasite | yes | yes | yes | https://www.youtube.com/watch?v=bM9QabAojCg | TMDB /movie/{id}/videos |
| spirited-away-2001 | Spirited Away | yes | yes | yes | https://www.youtube.com/watch?v=GAp2_0JJskk | TMDB /movie/{id}/videos |
| the-lion-king-1994 | The Lion King | yes | yes | yes | https://www.youtube.com/watch?v=lFzVJEksoDY | TMDB /movie/{id}/videos |
| mad-max-fury-road-2015 | Mad Max: Fury Road | yes | yes | yes | https://www.youtube.com/watch?v=MonFNCgK4WE | TMDB /movie/{id}/videos |
| la-la-land-2016 | La La Land | yes | yes | yes | https://www.youtube.com/watch?v=Zfy4rGzZDes | TMDB /movie/{id}/videos |
| the-grand-budapest-hotel-2014 | The Grand Budapest Hotel | yes | yes | yes | https://www.youtube.com/watch?v=G1jG8HUY4zI | TMDB /movie/{id}/videos |
| whiplash-2014 | Whiplash | yes | yes | yes | https://www.youtube.com/watch?v=Q7kZy3T6vRM | TMDB /movie/{id}/videos |
| get-out-2017 | Get Out | yes | yes | yes | https://www.youtube.com/watch?v=gsB70ZRY-hI | TMDB /movie/{id}/videos |
| coco-2017 | Coco | yes | yes | yes | https://www.youtube.com/watch?v=Rvr68u6k5sI | TMDB /movie/{id}/videos |
| the-martian-2015 | The Martian | yes | yes | yes | https://www.youtube.com/watch?v=ej3ioOneTy8 | TMDB /movie/{id}/videos |
| arrival-2016 | Arrival | yes | yes | yes | https://www.youtube.com/watch?v=7W1m5ER3I1Y | TMDB /movie/{id}/videos |
| back-to-the-future-1985 | Back to the Future | yes | yes | yes | https://www.youtube.com/watch?v=ez6WQ7IX72U | TMDB /movie/{id}/videos |
| amelie-2001 | Amelie | yes | yes | yes | https://www.youtube.com/watch?v=555A7T_kmIc | TMDB /movie/{id}/videos |
| gladiator-2000 | Gladiator | yes | yes | yes | https://www.youtube.com/watch?v=P5ieIbInFpg | TMDB /movie/{id}/videos |
| the-silence-of-the-lambs-1991 | The Silence of the Lambs | yes | yes | yes | https://www.youtube.com/watch?v=6iB21hsprAQ | TMDB /movie/{id}/videos |
| up-2009 | Up | yes | yes | yes | https://www.youtube.com/watch?v=Ajcdb4FAL7A | TMDB /movie/{id}/videos |
| knives-out-2019 | Knives Out | yes | yes | yes | https://www.youtube.com/watch?v=qOg3AoRc4nI | TMDB /movie/{id}/videos |
| everything-everywhere-all-at-once-2022 | Everything Everywhere All at Once | yes | yes | yes | https://www.youtube.com/watch?v=wxN1T1uxQ2g | TMDB /movie/{id}/videos |
| the-pursuit-of-happyness-2006 | The Pursuit of Happyness | yes | no | yes | https://www.youtube.com/watch?v=DMOBlEcRuw8 | TMDB /movie/{id}/videos |
| dune-2021 | Dune | yes | yes | yes | https://www.youtube.com/watch?v=w0HgHet0sxg | TMDB /movie/{id}/videos |
| paddington-2-2017 | Paddington 2 | yes | yes | yes | https://www.youtube.com/watch?v=07Um1PY_P4o | TMDB /movie/{id}/videos |
| your-name-2016 | Your Name | yes | yes | yes | https://www.youtube.com/watch?v=RuyHIkXdYf8 | TMDB /movie/{id}/videos |
| oppenheimer-2023 | Oppenheimer | yes | yes | yes | https://www.youtube.com/watch?v=qiuSBWVdgLI | TMDB /movie/{id}/videos |
| blade-runner-2049-2017 | Blade Runner 2049 | yes | yes | yes | https://www.youtube.com/watch?v=geFtxCSz8xI | TMDB /movie/{id}/videos |
| blade-runner-1982 | Blade Runner | yes | yes | yes | https://www.youtube.com/watch?v=qoEyZoOTtss | TMDB /movie/{id}/videos |
| ex-machina-2014 | Ex Machina | yes | yes | yes | https://www.youtube.com/watch?v=sDkEF7Db7Gw | TMDB /movie/{id}/videos |
| gravity-2013 | Gravity | yes | yes | yes | https://www.youtube.com/watch?v=OiTiKOy59o4 | TMDB /movie/{id}/videos |
| contact-1997 | Contact | yes | yes | yes | https://www.youtube.com/watch?v=s3hcz8OCd-Q | TMDB /movie/{id}/videos |
| moon-2009 | Moon | yes | yes | yes | https://www.youtube.com/watch?v=xV5udqNpP94 | TMDB /movie/{id}/videos |
| the-prestige-2006 | The Prestige | yes | yes | yes | https://www.youtube.com/watch?v=evIumJkQ8c4 | TMDB /movie/{id}/videos |
| memento-2000 | Memento | yes | yes | yes | https://www.youtube.com/watch?v=Wyc9TpJxf4A | TMDB /movie/{id}/videos |
| pulp-fiction-1994 | Pulp Fiction | yes | yes | yes | https://www.youtube.com/watch?v=tGpTpVyI_OQ | TMDB /movie/{id}/videos |
| goodfellas-1990 | Goodfellas | yes | yes | yes | https://www.youtube.com/watch?v=PTBRNXGQR9Q | TMDB /movie/{id}/videos |
| schindler-s-list-1993 | Schindler's List | yes | yes | yes | https://www.youtube.com/watch?v=mxphAlJID9U | TMDB /movie/{id}/videos |
| saving-private-ryan-1998 | Saving Private Ryan | yes | yes | yes | https://www.youtube.com/watch?v=RYExstiQlLc | TMDB /movie/{id}/videos |
| good-will-hunting-1997 | Good Will Hunting | yes | yes | yes | https://www.youtube.com/watch?v=ReIJ1lbL-Q8 | TMDB /movie/{id}/videos |
| dead-poets-society-1989 | Dead Poets Society | yes | no | yes | https://www.youtube.com/watch?v=l8TYfccpdEU | TMDB /movie/{id}/videos |
| the-intouchables-2011 | The Intouchables | yes | yes | yes | https://www.youtube.com/watch?v=dvdJ--DV0Uo | TMDB /movie/{id}/videos |
| life-is-beautiful-1997 | Life Is Beautiful | yes | no | yes | https://www.youtube.com/watch?v=pAYEQP8gx3w | TMDB /movie/{id}/videos |
| cinema-paradiso-1988 | Cinema Paradiso | yes | yes | yes | https://www.youtube.com/watch?v=JMyVSD6OvO8 | TMDB /movie/{id}/videos |
| amadeus-1984 | Amadeus | yes | yes | yes | https://www.youtube.com/watch?v=ZQV9yySOmhs | TMDB /movie/{id}/videos |
| pan-s-labyrinth-2006 | Pan's Labyrinth | yes | yes | yes | https://www.youtube.com/watch?v=6tYUOAMsydg | TMDB /movie/{id}/videos |
| princess-mononoke-1997 | Princess Mononoke | yes | yes | yes | https://www.youtube.com/watch?v=I1dHzoRl0sQ | TMDB /movie/{id}/videos |
| my-neighbor-totoro-1988 | My Neighbor Totoro | yes | yes | yes | https://www.youtube.com/watch?v=_nv94fL_IA8 | TMDB /movie/{id}/videos |
| howl-s-moving-castle-2004 | Howl's Moving Castle | yes | yes | yes | https://www.youtube.com/watch?v=ARCQf2CEr8k | TMDB /movie/{id}/videos |
| inside-out-2015 | Inside Out | yes | yes | yes | https://www.youtube.com/watch?v=1HFv47QHWJU | TMDB /movie/{id}/videos |
| wall-e-2008 | WALL-E | yes | yes | yes | https://www.youtube.com/watch?v=geplBr2fcZc | TMDB /movie/{id}/videos |
| the-incredibles-2004 | The Incredibles | yes | no | yes | https://www.youtube.com/watch?v=sJCjKQQOqT0 | TMDB /movie/{id}/videos |
| ratatouille-2007 | Ratatouille | yes | no | yes | https://www.youtube.com/watch?v=NgsQ8mVkN8w | TMDB /movie/{id}/videos |
| spider-man-into-the-spider-verse-2018 | Spider-Man: Into the Spider-Verse | yes | yes | yes | https://www.youtube.com/watch?v=tg52up16eq0 | TMDB /movie/{id}/videos |
| die-hard-1988 | Die Hard | yes | yes | yes | https://www.youtube.com/watch?v=4Wi28Vsi_ZU | TMDB /movie/{id}/videos |
| raiders-of-the-lost-ark-1981 | Raiders of the Lost Ark | yes | yes | yes | https://www.youtube.com/watch?v=0xQSIdSRlAk | TMDB /movie/{id}/videos |
| jurassic-park-1993 | Jurassic Park | yes | yes | yes | https://www.youtube.com/watch?v=Rz_FvTXa_qY | TMDB /movie/{id}/videos |
| terminator-2-judgment-day-1991 | Terminator 2: Judgment Day | yes | yes | yes | https://www.youtube.com/watch?v=BuBD2s2NmEM | TMDB /movie/{id}/videos |
| alien-1979 | Alien | yes | yes | yes | https://www.youtube.com/watch?v=sVwH0hIvV5k | TMDB /movie/{id}/videos |
| the-shining-1980 | The Shining | yes | yes | yes | https://www.youtube.com/watch?v=FZQvIJxG9Xs | TMDB /movie/{id}/videos |
| psycho-1960 | Psycho | yes | yes | yes | https://www.youtube.com/watch?v=D90QhegiVvo | TMDB /movie/{id}/videos |
| hereditary-2018 | Hereditary | yes | yes | yes | https://www.youtube.com/watch?v=MJNR58zaStE | TMDB /movie/{id}/videos |
| a-quiet-place-2018 | A Quiet Place | yes | yes | yes | https://www.youtube.com/watch?v=rqEnM25BsNQ | TMDB /movie/{id}/videos |
| se7en-1995 | Se7en | yes | yes | yes | https://www.youtube.com/watch?v=KPOuJGkpblk | TMDB /movie/{id}/videos |
| rear-window-1954 | Rear Window | yes | yes | yes | https://www.youtube.com/watch?v=f9fz8q962Dc | TMDB /movie/{id}/videos |
| casablanca-1942 | Casablanca | yes | yes | yes | https://www.youtube.com/watch?v=MF7JH_54d8c | TMDB /movie/{id}/videos |
| titanic-1997 | Titanic | yes | yes | yes | https://www.youtube.com/watch?v=oHY7D7K58BM | TMDB /movie/{id}/videos |
| the-notebook-2004 | The Notebook | yes | yes | yes | https://www.youtube.com/watch?v=FC6biTjEyZw | TMDB /movie/{id}/videos |
| before-sunrise-1995 | Before Sunrise | yes | yes | yes | https://www.youtube.com/watch?v=jGvcbSabADM | TMDB /movie/{id}/videos |
| eternal-sunshine-of-the-spotless-mind-2004 | Eternal Sunshine of the Spotless Mind | yes | no | yes | https://www.youtube.com/watch?v=c2e-bj6qy8Y | TMDB /movie/{id}/videos |
| lost-in-translation-2003 | Lost in Translation | yes | yes | yes | https://www.youtube.com/watch?v=1s4YQqnbnM8 | TMDB /movie/{id}/videos |
| little-miss-sunshine-2006 | Little Miss Sunshine | yes | yes | yes | https://www.youtube.com/watch?v=oabGaaCLZ5g | TMDB /movie/{id}/videos |
| the-princess-bride-1987 | The Princess Bride | yes | yes | yes | https://www.youtube.com/watch?v=KmXptjknRa8 | TMDB /movie/{id}/videos |
| groundhog-day-1993 | Groundhog Day | yes | yes | yes | https://www.youtube.com/watch?v=_ADlbEQG_VA | TMDB /movie/{id}/videos |
| monty-python-and-the-holy-grail-1975 | Monty Python and the Holy Grail | yes | yes | yes | https://www.youtube.com/watch?v=4b52A3sKz-I | TMDB /movie/{id}/videos |
| airplane-1980 | Airplane! | yes | yes | yes | https://www.youtube.com/watch?v=HMnVs287AJ4 | TMDB /movie/{id}/videos |
| 3-idiots-2009 | 3 Idiots | yes | no | yes | https://www.youtube.com/watch?v=zIKu9k50SDo | TMDB /movie/{id}/videos |
| dangal-2016 | Dangal | yes | yes | yes | https://www.youtube.com/watch?v=x_7YlGv9u1g | TMDB /movie/{id}/videos |
| lagaan-2001 | Lagaan | yes | no | no | - | none (resolved) |
| rrr-2022 | RRR | yes | yes | yes | https://www.youtube.com/watch?v=i4pjiLGUTtk | TMDB /movie/{id}/videos |
| baahubali-the-beginning-2015 | Baahubali: The Beginning | yes | yes | yes | https://www.youtube.com/watch?v=gon3cU1bdnk | TMDB /movie/{id}/videos |
| slumdog-millionaire-2008 | Slumdog Millionaire | yes | yes | yes | https://www.youtube.com/watch?v=AIzbwV7on6Q | TMDB /movie/{id}/videos |
| oldboy-2003 | Oldboy | yes | yes | yes | https://www.youtube.com/watch?v=tAaBkFChaRg | TMDB /movie/{id}/videos |
| train-to-busan-2016 | Train to Busan | yes | yes | yes | https://www.youtube.com/watch?v=4qm59Rcq1Fw | TMDB /movie/{id}/videos |
| crouching-tiger-hidden-dragon-2000 | Crouching Tiger, Hidden Dragon | yes | yes | yes | https://www.youtube.com/watch?v=q-HrIQLdaNE | TMDB /movie/{id}/videos |
| seven-samurai-1954 | Seven Samurai | yes | yes | yes | https://www.youtube.com/watch?v=RsRN65PlaIM | TMDB /movie/{id}/videos |
| city-of-god-2002 | City of God | yes | no | yes | https://www.youtube.com/watch?v=dcUOO4Itgmw | TMDB /movie/{id}/videos |
| her-2013 | Her | yes | yes | yes | https://www.youtube.com/watch?v=ne6p6MfLBxc | TMDB /movie/{id}/videos |
| the-truman-show-1998 | The Truman Show | yes | yes | yes | https://www.youtube.com/watch?v=N1VlDVRiFrk | TMDB /movie/{id}/videos |
| fight-club-1999 | Fight Club | yes | yes | yes | https://www.youtube.com/watch?v=dfeUzm6KF4g | TMDB /movie/{id}/videos |
| the-lord-of-the-rings-the-fellowship-of-the-ring-2001 | The Lord of the Rings: The Fellowship of the Ring | yes | yes | yes | https://www.youtube.com/watch?v=_nZdmwHrcnw | TMDB /movie/{id}/videos |
| star-wars-a-new-hope-1977 | Star Wars: A New Hope | yes | yes | yes | https://www.youtube.com/watch?v=i-vsILeJ8_8 | TMDB /movie/{id}/videos |
| harry-potter-and-the-philosopher-s-stone-2001 | Harry Potter and the Philosopher's Stone | yes | yes | yes | https://www.youtube.com/watch?v=l91Km49W9qI | TMDB /movie/{id}/videos |
| paddington-2014 | Paddington | yes | yes | yes | https://www.youtube.com/watch?v=5HiJSERyg2w | TMDB /movie/{id}/videos |
| the-social-network-2010 | The Social Network | yes | yes | yes | https://www.youtube.com/watch?v=lB95KLmpLR4 | TMDB /movie/{id}/videos |
| hidden-figures-2016 | Hidden Figures | yes | yes | yes | https://www.youtube.com/watch?v=5wfrDhgUMGI | TMDB /movie/{id}/videos |
| apollo-13-1995 | Apollo 13 | yes | yes | yes | https://www.youtube.com/watch?v=B1KJ9XeZuxA | TMDB /movie/{id}/videos |
| soul-2020 | Soul | yes | yes | yes | https://www.youtube.com/watch?v=Gs--6c7Hn_A | TMDB /movie/{id}/videos |
| edge-of-tomorrow-2014 | Edge of Tomorrow | yes | yes | yes | https://www.youtube.com/watch?v=eb8wTIcGLgQ | TMDB /movie/{id}/videos |
| rocky-1976 | Rocky | yes | yes | yes | https://www.youtube.com/watch?v=dmd9tEt9F30 | TMDB /movie/{id}/videos |
