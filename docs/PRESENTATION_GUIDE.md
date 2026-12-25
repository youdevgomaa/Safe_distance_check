# Safe Distance Check — Presentation Guide / دليل العرض

**English first, Arabic below. / الإنجليزية أولًا، والعربية بالأسفل.**

- [English](#english)
- [العربية](#arabic)

---

<a id="english"></a>

# English

## 1. The project in one sentence

We upload a **straight-down photo** (satellite or drone) of a road or parking lot, a
**cluster of 3 machines** finds every vehicle, and the website colours a car **red** if it is
**closer than 1 m** to the car in front of or behind it **in the same lane**, otherwise
**green**. The distributed version is **1.98× faster** on 6 workers and gives **exactly the
same answer** as the normal (serial) version.

## 2. Why this needs distributed computing

- Following too closely causes rear-end crashes. A city checking this from aerial photos has
  **thousands of photos**, each with **dozens of cars**.
- Every photo needs one pass of a neural network (YOLO). In our runs that is about
  **0.5 s of CPU per photo**, and a big satellite photo needs **several passes**.
- One process checks photos one by one. A cluster checks many photos (and many parts of a
  big photo) **at the same time**.

## 3. The pipeline, step by step

```
photo ──► [1] plan tasks ──► [2] detect vehicles (in parallel) ──► [3] merge pieces
                                                                          │
         website ◄── [5] draw red/green boxes ◄── [4] distance math ◄─────┘
```

### Step 1 — Plan the tasks (`src/common/tiles.py`, `plan_tasks`)
- **Small photo** (narrower than **2048 px**): **1 task** = the whole photo.
- **Big photo**: cut into **1024 px wide strips**. Each strip also gets a **halo**: an
  extra **10 %** of the photo width from its neighbours, so a car sitting on a cut line is
  still seen. Plus **one whole-photo task** (strip `-1`) for context.
- **Key rule:** the plan depends **only on the photo**, never on how many workers we have.
  (This rule came from our biggest failure, see section 8.)

### Step 2 — Detect the vehicles (`src/common/vision.py`)
- Model: **YOLOv8s-OBB** (Ultralytics), trained on **DOTA**, a dataset of satellite and
  aerial photos.
- **OBB = Oriented Bounding Box**: a **rotated** rectangle that hugs the car body, even
  when the car is diagonal. Normal boxes would be too big for diagonal cars, and the gaps
  would look smaller than they are.
- DOTA classes we keep: `small vehicle` → **car**, `large vehicle` → **truck**.
- Guesses below **40 % confidence** are ignored.
- Big pictures are **shrunk to 1024 px** (the DOTA training size). Small pictures are
  **never enlarged**, because enlarged cars look too big for the model and are missed.
- A box within **4 px** of a strip edge is marked as **cut** (only part of a car).

### Step 3 — Merge the pieces (`merge_pieces` in `tiles.py`)
- Because of the halo, the same car can be found by **two strips**, or found in **two halves**.
- Two whole boxes that overlap a lot (IoU ≥ 0.5) → **the same car seen twice** → keep one.
- A cut piece plus its other half (same rows, edges that meet) → **joined into one car**.
- Hand-checked test: **17 pieces → 10 vehicles** (`tests/test_tiles.py`).

### Step 4 — Distance math (`src/common/distance.py`)
- **The car is the ruler.** A car is about **4.5 m long**. If its rotated box is 90 px
  long, then 1 px = 4.5 / 90 = **5 cm**. (Truck 8 m, bus 12 m, motorcycle 2 m.)
- **Gap** = the shortest distance between the two rotated rectangles (Shapely polygon
  distance), times that scale. Bumper to bumper, side to side, or corner to corner,
  whatever is closest.
- **Same lane** = both conditions:
  1. same direction (headings within **20°**), and
  2. centres less than **1.75 m** apart sideways (half a 3.5 m lane).
- Same lane **and** gap < **1.0 m** → both cars are **red**.

### Step 5 — Show the result (`src/distributed/app.py`, Flask)
- Website at `http://localhost:8000`: upload up to 10 photos (20 MB).
- The result shows rotated red/green boxes with numbers, a table (type, confidence,
  nearest gap), the too-close pairs, and **which machine checked which strip**.

## 4. The cluster (distributed part)

```
             ┌──────────── one laptop, Docker Compose ─────────────┐
 browser ──► │ node0: Ray HEAD + website + driver  (2 workers)    │
             │ node1: Ray worker node              (2 workers)    │
             │ node2: Ray worker node              (2 workers)    │
             └─────────────────────────────────────────────────────┘
```

- **Docker Compose** starts 3 containers from **one image** (same Python packages
  everywhere, model baked in at `/models`). node1 and node2 wait until node0 is healthy
  (`ray status`) and restart if they fail.
- **Ray 2.60.0**: node0 is the **head**; node1 and node2 **join** it.
- **Workers = Ray actors** (`CarDetector`, `src/distributed/detector_actor.py`).
  6 workers, **1 CPU each**, **2 per node**. Each loads YOLO **once** and stays alive.
  Loading the model per task would waste seconds.
- **Pinned to nodes** with `NodeAffinitySchedulingStrategy`: worker *k* goes to node
  *k mod 3*. Without this, Ray put several workers on the same node.
- **`ray.put`**: each photo is stored **once** in Ray's object store, and the workers get a
  **reference**, not a copy per task.
- **Launch everything first, collect afterwards** (Week 5 rule): all tasks of all photos
  are sent round-robin, and then we wait for all results. Waiting after each task would
  make it serial again.
- **What travels:** photo reference + strip coordinates go to the workers; small lists of
  vehicles (type + corners) come back to node0.
- `OMP_NUM_THREADS=1` and `cv2.setNumThreads(1)`: one thread per worker, so 6 workers
  really means 6 CPUs and the speedup measurement is fair.

## 5. Serial vs distributed, and the correctness test

- **Serial** (`src/serial/run_serial.py`): one process runs the **same tasks** one after
  another. This is the baseline (evidence **E1**).
- **Distributed** (`src/distributed/run_distributed.py`): the same tasks spread over
  1, 2, 4 or 6 workers.
- **Correctness test** (`tests/test_correctness.py`, **E2**): runs both versions on the
  same photos and requires an **exact match**: the same vehicles (type + rotated corners)
  and the same too-close pairs with the same distances. Result: **PASS** on every photo,
  including a big photo that takes the strip + merge path.
- Unit tests checked by hand: `tests/test_distance.py` (gap 0.5 m → unsafe pair) and
  `tests/test_tiles.py` (17 pieces → 10 vehicles).

## 6. Results (evidence E3, E4)

22 photos (20 small ≈ 700 px + 2 big mosaics of 3208 px), 3 runs each, median:

| Version | Workers | Time (s) | Speedup | Efficiency |
|---|---|---|---|---|
| serial | 1 | 10.52 | – | – |
| distributed | 1 | 10.27 | 1.00× | 100 % |
| distributed | 2 | 7.35 | 1.40× | 70 % |
| distributed | 4 | 5.69 | 1.80× | 45 % |
| distributed | 6 | 5.19 | **1.98×** | 33 % |

**Speedup** = time with 1 worker ÷ time with N workers. **Efficiency** = speedup ÷ N.

**Why not 6× faster?** All 3 "machines" are containers on **one laptop**, sharing its
memory bandwidth and caches. We measured one YOLO call: **0.36 s** with 1 worker busy,
**0.64 s** with 3, **1.06 s** with 6. The CPUs are all busy (about 650 % CPU in
`docker stats`), but they wait on the same memory. On real separate machines, each node
brings its own memory, so the speedup should be much closer to the ideal line.

**Ray's own overhead is small:** 1 Ray worker takes 10.27 s vs 10.52 s serial for the same work.

## 7. Live demo plan (about 3 minutes)

```bash
cd "The Safe Distance project"
make up          # start the 3-node cluster (wait ~30 s)
make test        # unit tests + serial == distributed → PASS
make serial      # baseline time
make run         # 6 workers, shows which node checked which strip
```

Then open `http://localhost:8000`:
1. Upload a **small photo** (`biscuit_run_lot.jpg`) → "Small photo: checked whole, in 1 task".
2. Upload the **big Costco photo** (`costco_opening_day.jpg`) → white strip lines and node
   names on the photo (node0, node1, node2), red pairs in the parked rows.
3. Point at a red pair and read its gap from the table.

**If something breaks:** `make down && make up`. Have result screenshots ready as a backup.

## 8. What broke and how we fixed it (the story to tell)

- **Symptom:** our first distributed version was **2.4× slower** than serial
  (3.65 s vs 1.50 s) **and** gave a **different answer** (FAIL on 3 of 4 photos).
- **Hypotheses:** (1) Ray overhead, (2) workers not really parallel, (3) the two versions do
  different work.
- **Tests:** (1) 1 Ray worker ≈ serial time → overhead is small. (2) We printed the node of
  each strip → really spread over node0/1/2. (3) We counted YOLO calls → the old code cut
  every photo into **one strip per worker** = **7 YOLO calls per photo** instead of 1, and
  the cut lines split cars in half.
- **Root cause:** the **amount of work depended on the number of workers**.
- **Fix:** `plan_tasks(width)` depends **only on the photo**. Serial and distributed run the
  same tasks → **exact PASS**, and 1.98× faster.
- Other bugs: all detectors started on node0 (fixed: wait for 3 nodes), two detectors on one
  node (fixed: pinning), a highway photo found 2 cars instead of 15 because strips were
  enlarged (fixed: never enlarge).
- We also tested and **rejected** a wrong idea: "OpenCV threads cause the slowdown".
  Limiting threads changed nothing; the real limit is the shared laptop memory.

## 9. Repository tour (who did what)

| Path | What it does | Commit author |
|---|---|---|
| `docker-compose.yml`, `Dockerfile`, `requirements.txt`, `data/` | 3-node cluster, one image, pinned versions | Yossif |
| `src/common/distance.py` | car-as-ruler scale, gaps, same-lane rule, unsafe pairs | Mostafa Mohamed |
| `src/common/tiles.py` | strips + halo, merging pieces, `plan_tasks` | Mohamed Hany |
| `src/common/vision.py`, `photos.py`, `results.py`, `src/serial/` | YOLO detection, loading photos, CSV, serial baseline | Mohamed Ayman |
| `src/distributed/detector_actor.py`, `cluster.py` | Ray actors, pinning, launch / collect | Mahmoud Yousry |
| package layout, `tests/`, `.gitignore` | fix commit `fce9ab3` | Mahmoud Yousry |
| `benchmarks/` | runs 1/2/4/6 workers × 3, plots `docs/speedup.png` | Ahmed Sameh |
| `src/distributed/app.py` + `templates/`, `run_distributed.py` | website + distributed CLI | Yossif |
| `README.md`, `docs/FAILURE_LOG.md`, `docs/architecture.png` | documentation | Yossif |
| `CONTRIBUTIONS.md` | who did what, with commit ids | Ahmed Sameh |

**Suggested presenter split** (each person presents what they committed):
1. **Yossif:** problem, architecture, live demo, wrap-up.
2. **Mohamed Ayman:** detection with YOLOv8-OBB and the serial baseline.
3. **Mohamed Hany:** strips, halo and merging.
4. **Mostafa Mohamed:** distance math and the same-lane rule.
5. **Mahmoud Yousry:** Ray actors, pinning, launch/collect, the layout fix.
6. **Ahmed Sameh:** benchmarks, speedup chart, why it stops scaling.

## 10. Limitations and next steps (say them before you are asked)

- Speedup is limited by **one shared laptop**. Next: run on real separate machines.
- Distances are **estimates from one photo**. The scale comes from a car's length (4.5 m),
  so a short car or a van shifts the scale a little.
- **Parking lots show many red pairs**: parked cars nose to nose in double rows are less
  than 1 m apart and point the same way, so the rule flags them. The rule is designed for
  traffic lanes. Next: a "parked vs moving" filter, or use only road photos.
- The model misses some vehicles (snow-covered cars, unusual trucks); very small cars in
  low-resolution satellite photos (1 px ≈ 0.3–0.5 m) are hard.
- The same-lane rule can miss a car that is changing lanes or on a sharp curve.
- On very busy photos the number labels overlap; they should scale with the car size.

## 11. Questions the TA may ask, with answers

- **Why Ray and not plain multiprocessing?** Multiprocessing works on one machine only.
  Ray runs across machines, keeps the model loaded inside actors, and shares photos through
  its object store.
- **Why actors and not plain tasks?** Loading YOLO takes seconds. An actor loads it once
  and reuses it for every task.
- **How do you know the distributed answer is right?** The correctness test requires an
  exact match with serial: same vehicles, corners, pairs and distances. It prints PASS.
- **What happens to a car on a strip border?** The halo gives each strip 10 % extra width
  from its neighbours, so the car is seen; `merge_pieces` then joins the halves or removes
  the duplicate.
- **Why is efficiency only 33 % at 6 workers?** Shared memory bandwidth on one laptop. A
  single YOLO call gets about 3× slower when 6 run at once (0.36 s → 1.06 s).
- **Why 1 m?** It's the project's chosen threshold (`SAFE_DISTANCE_M = 1.0` in
  `distance.py`); one constant changes it.
- **How do you get meters from pixels with no camera information?** The car is the ruler:
  a car is about 4.5 m long, so its box length in pixels gives meters per pixel near that car.
- **What if a node dies?** Docker restarts node1/node2 (`restart: unless-stopped`) and they
  rejoin node0. Tasks already running on a dead node would have to be sent again; Ray can
  retry tasks, and that is a next step for us.
- **Where does the data come from?** Free-licence (CC BY 4.0) drone maps from
  OpenAerialMap, rebuilt by `data/fetch_oam.py`. Credits are in `data/sample/CREDITS.md`.
  Watermarked stock photos are kept out of Git.

---

<a id="arabic"></a>

<div dir="rtl">

# العربية

## ١. المشروع في جملة واحدة

نرفع **صورة مأخوذة من أعلى تمامًا** (قمر صناعي أو درون) لطريق أو موقف سيارات. يقوم
**كلستر من ٣ أجهزة** باكتشاف كل السيارات، ثم يلوّن الموقع السيارة باللون **الأحمر** إذا
كانت **أقرب من ١ متر** من السيارة التي أمامها أو خلفها **في نفس الحارة**، وإلا تكون
**خضراء**. النسخة الموزّعة **أسرع ١٫٩٨ مرة** على ٦ عمّال (workers)، وتعطي **نفس النتيجة
بالضبط** مثل النسخة العادية (التسلسلية / serial).

## ٢. لماذا نحتاج الحوسبة الموزّعة؟

- الاقتراب الشديد من السيارة الأمامية سبب شائع للحوادث الخلفية. مدينة تريد فحص ذلك من
  صور جوية عندها **آلاف الصور**، وفي كل صورة **عشرات السيارات**.
- كل صورة تحتاج تمريرة على شبكة عصبية (YOLO)، وهذا يأخذ حوالي **٠٫٥ ثانية من المعالج
  لكل صورة** في تجاربنا، والصورة الكبيرة تحتاج **عدة تمريرات**.
- البرنامج الواحد يفحص الصور واحدة تلو الأخرى، أما الكلستر فيفحص صورًا كثيرة (وأجزاء
  كثيرة من الصورة الكبيرة) **في نفس الوقت**.

## ٣. مراحل العمل خطوة بخطوة

</div>

```
photo ──► [1] plan tasks ──► [2] detect vehicles (in parallel) ──► [3] merge pieces
                                                                          │
         website ◄── [5] draw red/green boxes ◄── [4] distance math ◄─────┘
```

<div dir="rtl">

### الخطوة ١ — تخطيط المهام (`plan_tasks` في `src/common/tiles.py`)
- **صورة صغيرة** (عرضها أقل من **٢٠٤٨ بكسل**): **مهمة واحدة** = الصورة كاملة.
- **صورة كبيرة**: تُقطَّع إلى **شرائط عرضها ١٠٢٤ بكسل**. كل شريحة تأخذ أيضًا **هالة
  (halo)**: جزء إضافي **١٠٪** من عرض الصورة من الشرائح المجاورة، حتى لا تضيع السيارة
  الواقعة على خط القطع. بالإضافة إلى **مهمة للصورة كاملة** (رقم الشريحة `-1`).
- **القاعدة الأهم:** خطة المهام تعتمد **على الصورة فقط**، وليس على عدد العمّال أبدًا.
  (هذه القاعدة جاءت من أكبر خطأ وقعنا فيه، انظر القسم ٨.)

### الخطوة ٢ — اكتشاف السيارات (`src/common/vision.py`)
- النموذج: **YOLOv8s-OBB** من Ultralytics، مُدرَّب على **DOTA** وهي مجموعة صور أقمار
  صناعية وصور جوية.
- **OBB = صندوق محيط مائل (Oriented Bounding Box)**: مستطيل **مائل** يلتصق بجسم السيارة
  حتى لو كانت مائلة. الصندوق العادي يكون أكبر من السيارة المائلة فتظهر المسافات أصغر من
  حقيقتها.
- الأنواع التي نأخذها من DOTA: `small vehicle` ← **سيارة**، `large vehicle` ← **شاحنة**.
- نتجاهل أي تخمين ثقته أقل من **٤٠٪**.
- الصور الكبيرة **تُصغَّر إلى ١٠٢٤ بكسل** (حجم التدريب في DOTA)، والصور الصغيرة **لا
  تُكبَّر أبدًا**، لأن تكبيرها يجعل السيارات تبدو أكبر من اللازم فلا يراها النموذج.
- الصندوق القريب من حافة الشريحة بأقل من **٤ بكسل** يُعتبر **مقطوعًا** (جزء من سيارة).

### الخطوة ٣ — دمج الأجزاء (`merge_pieces` في `tiles.py`)
- بسبب الهالة، قد تكتشف **شريحتان** نفس السيارة، أو تظهر السيارة **نصفين**.
- صندوقان كاملان متداخلان بقوة (IoU ≥ 0.5) ← **نفس السيارة مرتين** ← نحتفظ بواحد.
- جزء مقطوع مع نصفه الآخر (نفس الصفوف، وحوافهما تتقابل) ← **يُدمجان في سيارة واحدة**.
- اختبار محسوب باليد: **١٧ جزءًا ← ١٠ مركبات** (`tests/test_tiles.py`).

### الخطوة ٤ — حساب المسافة (`src/common/distance.py`)
- **السيارة هي المسطرة.** طول السيارة حوالي **٤٫٥ متر**. إذا كان طول صندوقها ٩٠ بكسل،
  فإن البكسل الواحد = ٤٫٥ ÷ ٩٠ = **٥ سم**. (الشاحنة ٨ م، الأتوبيس ١٢ م، الموتوسيكل ٢ م.)
- **المسافة** = أقصر مسافة بين المستطيلين المائلين (باستخدام Shapely) مضروبة في هذا
  المقياس: من الصدام للصدام، أو من الجانب للجانب، أو من الركن للركن، أيها أقرب.
- **نفس الحارة** = الشرطان معًا:
  ١. نفس الاتجاه (الفرق بين الاتجاهين أقل من **٢٠ درجة**)،
  ٢. المسافة الجانبية بين المركزين أقل من **١٫٧٥ متر** (نصف حارة عرضها ٣٫٥ م).
- نفس الحارة **و** المسافة أقل من **١٫٠ متر** ← السيارتان **باللون الأحمر**.

### الخطوة ٥ — عرض النتيجة (`src/distributed/app.py` باستخدام Flask)
- الموقع على `http://localhost:8000`: نرفع حتى ١٠ صور (٢٠ ميجابايت).
- النتيجة: صناديق مائلة حمراء/خضراء بأرقام، وجدول (النوع، الثقة، أقرب مسافة)، والأزواج
  القريبة جدًا، و**أي جهاز فحص أي شريحة**.

## ٤. الكلستر (الجزء الموزّع)

</div>

```
             ┌──────────── one laptop, Docker Compose ─────────────┐
 browser ──► │ node0: Ray HEAD + website + driver  (2 workers)    │
             │ node1: Ray worker node              (2 workers)    │
             │ node2: Ray worker node              (2 workers)    │
             └─────────────────────────────────────────────────────┘
```

<div dir="rtl">

- **Docker Compose** يشغّل ٣ حاويات (containers) من **صورة (image) واحدة**: نفس مكتبات
  بايثون في كل مكان، والنموذج محفوظ داخلها في `/models`. الجهازان node1 و node2
  ينتظران حتى يصبح node0 جاهزًا (`ray status`)، ويُعاد تشغيلهما إذا توقفا.
- **Ray 2.60.0**: الجهاز node0 هو **الرأس (head)**، و node1 و node2 **ينضمّان** إليه.
- **العمّال = Ray actors** (الكلاس `CarDetector` في `src/distributed/detector_actor.py`):
  ٦ عمّال، **معالج واحد لكل عامل**، **٢ على كل جهاز**. كل عامل يحمّل YOLO **مرة واحدة**
  ويبقى شغّالًا. تحميل النموذج مع كل مهمة يضيّع ثوانٍ.
- **تثبيت كل عامل على جهاز** باستخدام `NodeAffinitySchedulingStrategy`: العامل رقم *k*
  يذهب إلى الجهاز *k mod 3*. بدون ذلك كان Ray يضع أكثر من عامل على نفس الجهاز.
- **`ray.put`**: كل صورة تُخزَّن **مرة واحدة** في مخزن الكائنات (object store) الخاص بـ Ray،
  والعمّال يأخذون **مرجعًا (reference)** لها، وليس نسخة مع كل مهمة.
- **أرسل كل المهام أولًا، ثم اجمع النتائج** (قاعدة الأسبوع الخامس): نرسل كل مهام كل الصور
  بالتناوب على العمّال، ثم ننتظر النتائج كلها. الانتظار بعد كل مهمة يرجعها تسلسلية.
- **ما الذي ينتقل؟** مرجع الصورة وإحداثيات الشريحة تذهب للعمّال، وقوائم صغيرة من
  المركبات (النوع والأركان) ترجع إلى node0.
- `OMP_NUM_THREADS=1` و `cv2.setNumThreads(1)`: خيط (thread) واحد لكل عامل، حتى تكون ٦
  عمّال تعني فعلًا ٦ معالجات ويكون قياس التسريع عادلًا.

## ٥. التسلسلي مقابل الموزّع، واختبار الصحة

- **التسلسلي** (`src/serial/run_serial.py`): برنامج واحد ينفّذ **نفس المهام** واحدة بعد
  الأخرى. هذا هو خط الأساس (الدليل **E1**).
- **الموزّع** (`src/distributed/run_distributed.py`): نفس المهام موزّعة على ١ أو ٢ أو ٤
  أو ٦ عمّال.
- **اختبار الصحة** (`tests/test_correctness.py`، الدليل **E2**): يشغّل النسختين على نفس
  الصور ويطلب **تطابقًا تامًا**: نفس المركبات (النوع والأركان المائلة) ونفس الأزواج
  القريبة بنفس المسافات. النتيجة: **PASS** على كل الصور، ومنها صورة كبيرة تمر بمرحلة
  التقطيع والدمج.
- اختبارات وحدة محسوبة باليد: `tests/test_distance.py` (مسافة ٠٫٥ م ← زوج غير آمن)
  و `tests/test_tiles.py` (١٧ جزءًا ← ١٠ مركبات).

## ٦. النتائج (الدليلان E3 و E4)

٢٢ صورة (٢٠ صورة صغيرة حوالي ٧٠٠ بكسل + صورتان كبيرتان ٣٢٠٨ بكسل)، ٣ مرات لكل إعداد،
والقيمة الوسيطة (median):

</div>

| Version | Workers | Time (s) | Speedup | Efficiency |
|---|---|---|---|---|
| serial | 1 | 10.52 | – | – |
| distributed | 1 | 10.27 | 1.00× | 100 % |
| distributed | 2 | 7.35 | 1.40× | 70 % |
| distributed | 4 | 5.69 | 1.80× | 45 % |
| distributed | 6 | 5.19 | **1.98×** | 33 % |

<div dir="rtl">

**التسريع (Speedup)** = الزمن بعامل واحد ÷ الزمن بعدد N من العمّال.
**الكفاءة (Efficiency)** = التسريع ÷ N.

**لماذا ليس أسرع ٦ مرات؟** الأجهزة الثلاثة في الحقيقة حاويات على **لابتوب واحد**،
تتشارك نفس عرض نطاق الذاكرة (memory bandwidth) والكاش. قسنا نداءً واحدًا لـ YOLO:
**٠٫٣٦ ث** وعامل واحد يعمل، **٠٫٦٤ ث** مع ٣ عمّال، **١٫٠٦ ث** مع ٦ عمّال. كل المعالجات
مشغولة (حوالي ٦٥٠٪ في `docker stats`) لكنها تنتظر نفس الذاكرة. على أجهزة حقيقية منفصلة
كل جهاز له ذاكرته، فيقترب التسريع كثيرًا من الخط المثالي.

**تكلفة Ray نفسه صغيرة:** عامل Ray واحد يأخذ ١٠٫٢٧ ث مقابل ١٠٫٥٢ ث للتسلسلي لنفس العمل.

## ٧. خطة العرض الحي (حوالي ٣ دقائق)

</div>

```bash
cd "The Safe Distance project"
make up          # start the 3-node cluster (wait ~30 s)
make test        # unit tests + serial == distributed → PASS
make serial      # baseline time
make run         # 6 workers, shows which node checked which strip
```

<div dir="rtl">

ثم نفتح `http://localhost:8000`:
١. نرفع **صورة صغيرة** (`biscuit_run_lot.jpg`) ← تظهر رسالة "Small photo: checked whole, in 1 task".
٢. نرفع **صورة كوستكو الكبيرة** (`costco_opening_day.jpg`) ← تظهر خطوط الشرائط البيضاء
   وأسماء الأجهزة (node0، node1، node2)، وأزواج حمراء في صفوف السيارات المركونة.
٣. نشير إلى زوج أحمر ونقرأ مسافته من الجدول.

**لو حدثت مشكلة:** `make down && make up`، وجهّزوا صور النتائج مسبقًا كخطة بديلة.

## ٨. ما الذي تعطّل وكيف أصلحناه (القصة التي نحكيها)

- **العَرَض:** أول نسخة موزّعة كانت **أبطأ ٢٫٤ مرة** من التسلسلية (٣٫٦٥ ث مقابل ١٫٥٠ ث)
  **و** أعطت **نتيجة مختلفة** (FAIL في ٣ من ٤ صور).
- **الفرضيات:** (١) تكلفة Ray، (٢) العمّال لا يعملون بالتوازي فعلًا، (٣) النسختان تؤديان
  عملًا مختلفًا.
- **الاختبارات:** (١) عامل Ray واحد ≈ زمن التسلسلي ← التكلفة صغيرة. (٢) طبعنا جهاز كل
  شريحة ← موزّعة فعلًا على node0/1/2. (٣) عددنا نداءات YOLO ← الكود القديم كان يقطع كل
  صورة إلى **شريحة لكل عامل** = **٧ نداءات YOLO لكل صورة** بدل نداء واحد، وخطوط القطع
  كانت تقسم السيارات نصفين.
- **السبب الجذري:** **كمية العمل كانت تعتمد على عدد العمّال**.
- **الإصلاح:** `plan_tasks(width)` تعتمد **على الصورة فقط**. التسلسلي والموزّع ينفّذان
  نفس المهام ← **PASS تام**، وأسرع ١٫٩٨ مرة.
- أخطاء أخرى: كل الكاشفات بدأت على node0 (الحل: ننتظر حتى تنضم الأجهزة الثلاثة)،
  كاشفان على نفس الجهاز (الحل: التثبيت)، صورة طريق سريع اكتشفت سيارتين بدل ١٥ لأن الشرائط
  كانت تُكبَّر (الحل: لا تكبير أبدًا).
- اختبرنا أيضًا فكرة خاطئة و**رفضناها**: "خيوط OpenCV هي سبب البطء". تقليل الخيوط لم
  يغيّر شيئًا، والحد الحقيقي هو ذاكرة اللابتوب المشتركة.

## ٩. جولة في المستودع (من فعل ماذا)

</div>

| Path | What it does | Commit author |
|---|---|---|
| `docker-compose.yml`, `Dockerfile`, `requirements.txt`, `data/` | 3-node cluster, one image, pinned versions | Yossif |
| `src/common/distance.py` | car-as-ruler scale, gaps, same-lane rule, unsafe pairs | Mostafa Mohamed |
| `src/common/tiles.py` | strips + halo, merging pieces, `plan_tasks` | Mohamed Hany |
| `src/common/vision.py`, `photos.py`, `results.py`, `src/serial/` | YOLO detection, loading photos, CSV, serial baseline | Mohamed Ayman |
| `src/distributed/detector_actor.py`, `cluster.py` | Ray actors, pinning, launch / collect | Mahmoud Yousry |
| package layout, `tests/`, `.gitignore` | fix commit `fce9ab3` | Mahmoud Yousry |
| `benchmarks/` | runs 1/2/4/6 workers × 3, plots `docs/speedup.png` | Ahmed Sameh |
| `src/distributed/app.py` + `templates/`, `run_distributed.py` | website + distributed CLI | Yossif |
| `README.md`, `docs/FAILURE_LOG.md`, `docs/architecture.png` | documentation | Yossif |
| `CONTRIBUTIONS.md` | who did what, with commit ids | Ahmed Sameh |

<div dir="rtl">

**تقسيم مقترح للعرض** (كل شخص يشرح ما قام برفعه):
١. **يوسف:** المشكلة، المعمارية، العرض الحي، الخاتمة.
٢. **محمد أيمن:** اكتشاف السيارات بـ YOLOv8-OBB والنسخة التسلسلية.
٣. **محمد هاني:** الشرائط والهالة والدمج.
٤. **مصطفى محمد:** حساب المسافة وقاعدة نفس الحارة.
٥. **محمود يسري:** Ray actors والتثبيت وإرسال/جمع المهام، وإصلاح هيكل المجلدات.
٦. **أحمد سامح:** القياسات (benchmarks)، رسم التسريع، ولماذا يتوقف التسريع.

## ١٠. القيود والخطوات القادمة (قولوها قبل أن تُسألوا)

- التسريع محدود بسبب **لابتوب واحد مشترك**. الخطوة القادمة: التشغيل على أجهزة منفصلة حقيقية.
- المسافات **تقديرية من صورة واحدة**: المقياس يأتي من طول السيارة (٤٫٥ م)، فالسيارة
  القصيرة أو الفان تغيّر المقياس قليلًا.
- **مواقف السيارات تُظهر أزواجًا حمراء كثيرة**: السيارات المركونة وجهًا لوجه في صفوف
  مزدوجة تكون أقل من ١ م وبنفس الاتجاه، فتعتبرها القاعدة غير آمنة. القاعدة مصمّمة لحارات
  المرور. الخطوة القادمة: فلتر "مركونة أم متحركة"، أو استخدام صور الطرق فقط.
- النموذج يفوّت بعض المركبات (سيارات مغطاة بالثلج، شاحنات غير معتادة)، والسيارات الصغيرة
  جدًا في صور الأقمار الصناعية منخفضة الدقة (البكسل ≈ ٠٫٣–٠٫٥ م) صعبة.
- قاعدة نفس الحارة قد تفوّت سيارة تغيّر حارتها أو في منحنى حاد.
- في الصور المزدحمة جدًا تتداخل أرقام السيارات، ويجب أن يتناسب حجمها مع حجم السيارة.

## ١١. أسئلة متوقعة من المعيد، مع إجاباتها

- **لماذا Ray وليس multiprocessing العادي؟** الـ multiprocessing يعمل على جهاز واحد فقط.
  أما Ray فيعمل عبر أجهزة متعددة، ويُبقي النموذج محمّلًا داخل الـ actors، ويشارك الصور عبر
  مخزن الكائنات.
- **لماذا actors وليس tasks عادية؟** تحميل YOLO يأخذ ثوانٍ، والـ actor يحمّله مرة واحدة
  ويستخدمه مع كل المهام.
- **كيف تعرفون أن النتيجة الموزّعة صحيحة؟** اختبار الصحة يطلب تطابقًا تامًا مع التسلسلي:
  نفس المركبات والأركان والأزواج والمسافات، ويطبع PASS.
- **ماذا يحدث لسيارة على حدود شريحتين؟** الهالة تعطي كل شريحة ١٠٪ إضافية من جيرانها
  فتُرى السيارة، ثم تقوم `merge_pieces` بدمج النصفين أو حذف المكرر.
- **لماذا الكفاءة ٣٣٪ فقط مع ٦ عمّال؟** بسبب عرض نطاق الذاكرة المشترك على لابتوب واحد:
  نداء YOLO الواحد يصبح أبطأ حوالي ٣ مرات عندما يعمل ٦ في نفس الوقت (٠٫٣٦ ← ١٫٠٦ ث).
- **لماذا ١ متر؟** هذا الحد الذي اخترناه للمشروع (`SAFE_DISTANCE_M = 1.0` في
  `distance.py`)، وتغييره يكون بتعديل ثابت واحد.
- **كيف تحسبون الأمتار من البكسلات بدون معلومات الكاميرا؟** السيارة هي المسطرة: طولها
  حوالي ٤٫٥ م، فطول صندوقها بالبكسل يعطينا عدد الأمتار لكل بكسل حول هذه السيارة.
- **ماذا لو توقف جهاز؟** Docker يعيد تشغيل node1/node2 (`restart: unless-stopped`)
  وينضمان إلى node0 من جديد. المهام التي كانت تعمل على الجهاز المتوقف يجب إرسالها مرة
  أخرى؛ Ray يمكنه إعادة المحاولة، وهذه خطوة قادمة لنا.
- **من أين البيانات؟** خرائط درون برخصة حرة (CC BY 4.0) من OpenAerialMap، نعيد بناءها
  بـ `data/fetch_oam.py`، والمصادر مكتوبة في `data/sample/CREDITS.md`. الصور التجارية
  التي عليها علامة مائية لا نرفعها على Git.

</div>
