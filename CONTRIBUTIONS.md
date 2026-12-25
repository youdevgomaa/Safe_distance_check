# Contributions

Each row lists the commits that member authored on `main`. The team changed the task split
during the project, so this table follows the Git history, not the first plan.

| Member | GitHub | Owned files / parts | Commits | Share |
|---|---|---|---|---|
| Yossif Gomaa (leader) | [@youdevgomaa](https://github.com/youdevgomaa) | repo skeleton (`README.md`, `Makefile`, `CONTRIBUTIONS.md`), Docker setup (`Dockerfile`, `docker-compose.yml`, `requirements.txt`, `data/`), website `src/distributed/app.py` + `templates/`, `run_distributed.py`, `README.md`, `docs/FAILURE_LOG.md`, `docs/architecture.png` | `2fab067`\*, `9726c96`\*, `f87946c`, `b3280a8`, `60ca699`, `267c74c`, `70b4e56`, and the commit that added the video link and these shares | 53% (8/15) |
| Mohamed Ayman | [@mohamedalshafei88-design](https://github.com/mohamedalshafei88-design) | vehicle detection `src/common/vision.py`, `photos.py`, `results.py`, serial baseline `src/serial/run_serial.py` | `401ff65` | 7% (1/15) |
| Mahmoud Yousry | [@MahmoudYousry4](https://github.com/MahmoudYousry4) | Ray workers `src/distributed/detector_actor.py`, `cluster.py`; package layout, `tests/`, `.gitignore` | `0b5ff17`\*\*, `fce9ab3` | 13% (2/15) |
| Mohamed Hany | [@mh2505299-png](https://github.com/mh2505299-png) | strips + merging `src/common/tiles.py` | `e762774` | 7% (1/15) |
| Mostafa Mohamed | [@Muztafa-del](https://github.com/Muztafa-del) | distance math `src/common/distance.py` | `fcd60b1` | 7% (1/15) |
| Ahmed Sameh | [@Ahmedsamehemam](https://github.com/Ahmedsamehemam) | benchmarks `benchmarks/`, `docs/speedup.png`; this file | `5967946`\*\*, `befd0ee` | 13% (2/15) |

\* Committed from Yossif's laptop while its global Git identity was still set to another
account ("Ahmed Mustafa"); the work is Yossif's.

\*\* Committed from Yossif's laptop under Yossif's name; the commit message names the real
author ("by Mahmoud Yousry", "by Ahmed Sameh"). Later commits from that laptop use
`git commit --author=...` so GitHub credits the right person.

Shares are each member's part of the 15 commits listed above (merge commits are not counted;
\*\* commits count for the member named in the message), rounded to add up to 100%.
