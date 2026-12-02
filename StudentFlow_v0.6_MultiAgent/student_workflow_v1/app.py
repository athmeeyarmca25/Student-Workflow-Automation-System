from flask import Flask, render_template, request, redirect, url_for, flash
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
import os, sqlite3, datetime, re, uuid

try:
    import pymupdf
except ImportError:
    try:
        import fitz as pymupdf
    except ImportError:
        pymupdf = None

load_dotenv()

app = Flask(__name__)
app.secret_key = 'studentflow-local-prototype-secret'
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads')
DB_PATH = os.path.join(BASE_DIR, 'tasks.db')
os.makedirs(UPLOAD_DIR, exist_ok=True)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject TEXT DEFAULT 'General',
            deadline TEXT,
            priority TEXT DEFAULT 'Medium',
            status TEXT DEFAULT 'Pending',
            source TEXT DEFAULT 'Manual entry',
            instructions TEXT DEFAULT '',
            task_type TEXT DEFAULT 'Academic task'
        )''')
        columns = {row[1] for row in conn.execute('PRAGMA table_info(tasks)').fetchall()}
        if 'task_type' not in columns:
            conn.execute("ALTER TABLE tasks ADD COLUMN task_type TEXT DEFAULT 'Academic task'")


def priority_for(deadline):
    if not deadline:
        return 'Medium'
    try:
        days = (datetime.date.fromisoformat(deadline) - datetime.date.today()).days
    except ValueError:
        return 'Medium'
    if days <= 2:
        return 'High'
    if days <= 7:
        return 'Medium'
    return 'Low'


MONTHS = {m.lower(): i for i, m in enumerate(['January','February','March','April','May','June','July','August','September','October','November','December'], 1)}
MONTHS.update({m[:3].lower(): i for i, m in enumerate(['January','February','March','April','May','June','July','August','September','October','November','December'], 1)})
DATE_PATTERNS = [
    re.compile(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b'),
    re.compile(r'\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})\b'),
    re.compile(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s*(\d{4})?\b', re.I),
    re.compile(r'\b(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(\d{4}))?\b', re.I),
]
WEEKDAYS = {name.lower(): idx for idx, name in enumerate(['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'])}


def parse_date(text):
    today = datetime.date.today()
    # Relative day phrases.
    m = re.search(r'\b(in|within)\s+(\d{1,2})\s+days?\b', text, re.I)
    if m:
        return (today + datetime.timedelta(days=int(m.group(2)))).isoformat(), m.group(0)
    m = re.search(r'\b(before|by)\s+(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b', text, re.I)
    if m:
        target = WEEKDAYS[m.group(2).lower()]
        days_ahead = (target - today.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        return (today + datetime.timedelta(days=days_ahead)).isoformat(), m.group(0)
    m = re.search(r'\b(today|tomorrow)\b', text, re.I)
    if m:
        offset = 0 if m.group(1).lower() == 'today' else 1
        return (today + datetime.timedelta(days=offset)).isoformat(), m.group(0)
    m = re.search(r'\b(next\s+)?(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b', text, re.I)
    if m:
        target = WEEKDAYS[m.group(2).lower()]
        days_ahead = (target - today.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        if m.group(1):
            days_ahead = days_ahead + (7 if days_ahead < 7 else 0)
        return (today + datetime.timedelta(days=days_ahead)).isoformat(), m.group(0)
    for idx, pat in enumerate(DATE_PATTERNS):
        m = pat.search(text)
        if not m:
            continue
        try:
            if idx == 0:
                y, mo, d = map(int, m.groups())
            elif idx == 1:
                # Indian notices commonly use DD/MM/YYYY. Treat the first number as day.
                d, mo, y = map(int, m.groups())
                if y < 100:
                    y += 2000
            elif idx == 2:
                d = int(m.group(1)); mo = MONTHS[m.group(2)[:3].lower()]; y = int(m.group(3)) if m.group(3) else today.year
            else:
                mo = MONTHS[m.group(1)[:3].lower()]; d = int(m.group(2)); y = int(m.group(3)) if m.group(3) else today.year
            candidate = datetime.date(y, mo, d)
            has_year = (idx in (0, 1)) or (m.group(3) is not None if idx in (2, 3) else False)
            if not has_year and candidate < today:
                candidate = candidate.replace(year=today.year + 1)
            return candidate.isoformat(), m.group(0)
        except (ValueError, KeyError, TypeError):
            continue
    return None, None


TASK_WORDS = re.compile(r'\b(assignment|assignments|submit(?:ted|ting)?|submission|present(?:ation|ations)?|seminar|exam(?:ination)?|test|quiz|lab(?:oratory)?\s+(?:record|work|session)|project|complete|register|attend|deadline|due|upload|prepare|report|workshop|assessment|viva|practical|demonstration|demo|review)\b', re.I)
ACTION_WORDS = re.compile(r'\b(must|shall|required|request(?:ed)?|need(?:s)? to|should|submit|complete|attend|prepare|upload|register|conducted|scheduled|deadline|due|please|will be held|will take place|is due|are due|has to|have to)\b', re.I)
TASK_NOUNS = re.compile(r'\b(assignment|assignments|presentation|presentations|seminar|exam|examination|test|quiz|lab(?:oratory)?\s+(?:record|work|session)|project|report|workshop|assessment|viva|practical|demonstration|demo|review)\b', re.I)
BOILERPLATE = re.compile(r'\b(academic notice|department notice|this sample|intentionally uses|to test task detection|end of sample|prepare accordingly|notice for studentflow|studentflow v0\.)\b', re.I)
SUBJECTS = ['Software Testing', 'Blockchain Technology', 'Blockchain', 'Cloud Computing', 'Computer Networks', 'Data Science', 'Artificial Intelligence', 'Machine Learning', 'Design and Analysis of Algorithms', 'Algorithms', 'Advanced Java', 'Java', 'Web Technologies', 'Web Technology', 'Database Management', 'Operating Systems', 'Software Project Management', 'Cyber Security', 'Big Data', 'Computer Architecture']


def infer_subject(text):
    low = text.lower()
    for s in sorted(SUBJECTS, key=len, reverse=True):
        if s.lower() in low:
            return s
    return 'General'


def infer_type(text):
    low = text.lower()
    if 'presentation' in low or 'seminar' in low:
        return 'Presentation'
    if re.search(r'\bquiz\b', low):
        return 'Quiz'
    if re.search(r'\b(exam|examination|test|viva)\b', low):
        return 'Exam / Test'
    if re.search(r'\b(lab|laboratory|practical)\b', low):
        return 'Lab / Practical'
    if 'project' in low or 'demonstration' in low or re.search(r'\bdemo\b', low):
        return 'Project / Demo'
    if 'review' in low:
        return 'Review'
    if 'report' in low:
        return 'Report'
    if 'workshop' in low or 'event' in low:
        return 'Event'
    if any(x in low for x in ['assignment', 'submit', 'submission']):
        return 'Assignment'
    return 'Academic task'


def clean_title(text, date_phrase=None):
    # Build a compact title from the recognized subject and activity type rather than
    # copying entire notice sentences or fragments into the task list.
    subject = infer_subject(text)
    task_type = infer_type(text)
    if subject != 'General':
        if task_type == 'Presentation':
            return f'{subject} Seminar Presentation'
        if task_type == 'Quiz':
            return f'{subject} Quiz'
        if task_type == 'Exam / Test':
            return f'{subject} Examination'
        if task_type == 'Lab / Practical':
            return f'{subject} Lab / Practical'
        if task_type == 'Project / Demo':
            return f'{subject} Project / Demonstration'
        if task_type == 'Review':
            return f'{subject} Review'
        return f'{subject} {task_type}'
    title = text.strip().strip('-•*0123456789. )(')
    if date_phrase:
        title = re.sub(re.escape(date_phrase), ' ', title, flags=re.I)
    title = re.sub(r'\b(by|before|on|due|deadline|scheduled for|schedule for|must be completed|must be submitted|should be submitted|students must|student must|submit|complete|please|kindly|requested to|are requested to|is required to|are required to|shall be|must|should|informed that|students are|student are)\b', ' ', title, flags=re.I)
    title = re.sub(r'\s+', ' ', title).strip(' .,:;-')
    title = re.sub(r'^(the|a|an|students|student)\s+', '', title, flags=re.I)
    title = re.sub(r'\s+(is|are|has|have)$', '', title, flags=re.I)
    title = re.sub(r'\s+', ' ', title).strip(' .,:;-')
    if len(title) > 90:
        title = title[:87].rstrip() + '...'
    return title or text.strip()[:90]


def split_notice_chunks(text):
    # Join PDF line wraps within numbered/bulleted items before detecting tasks.
    # Each list item is kept as a single statement so a wrapped deadline/action
    # is not separated from the activity it belongs to.
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    chunks = []
    current_item = []
    paragraph = []
    def flush_paragraph():
        nonlocal paragraph
        if paragraph:
            joined = ' '.join(paragraph)
            chunks.extend(re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', joined))
            paragraph = []
    def flush_item():
        nonlocal current_item
        if current_item:
            chunks.append(' '.join(current_item))
            current_item = []
    for line in lines:
        list_item = bool(re.match(r'^(?:\d+[.)]|[-•*])\s*', line))
        if list_item:
            flush_paragraph()
            flush_item()
            current_item.append(re.sub(r'^(?:\d+[.)]|[-•*])\s*', '', line))
        elif current_item and BOILERPLATE.search(line):
            # Boilerplate after a list item is a new paragraph, not a continuation
            # of the final task's sentence.
            flush_item()
            paragraph.append(line)
        elif current_item:
            current_item.append(line)
        else:
            paragraph.append(line)
    flush_paragraph()
    flush_item()
    final = []
    for chunk in chunks:
        final.extend(re.split(r'\s*;\s*', chunk))
    return [re.sub(r'\s+', ' ', c).strip(' •\t') for c in final if c.strip(' •\t')]


def extract_candidates(text):
    candidates = []
    seen = set()
    for chunk in split_notice_chunks(text):
        if BOILERPLATE.search(chunk):
            continue
        # Require both an academic activity noun and an action/deadline signal.
        # A keyword appearing in descriptive text alone is not enough.
        if not TASK_NOUNS.search(chunk) or not ACTION_WORDS.search(chunk):
            continue
        # Reject fragments that are instructions without an identifiable activity.
        deadline, date_phrase = parse_date(chunk)
        subject = infer_subject(chunk)
        task_type = infer_type(chunk)
        title = clean_title(chunk, date_phrase)
        if len(title) < 5 or title.lower() in {'prepare accordingly', 'end of sample'}:
            continue
        # Confidence is a heuristic evidence score, not a calibrated probability.
        confidence_score = 0
        if TASK_NOUNS.search(chunk): confidence_score += 1
        if ACTION_WORDS.search(chunk): confidence_score += 1
        if subject != 'General': confidence_score += 1
        if deadline: confidence_score += 1
        confidence = 'High' if confidence_score >= 3 and deadline else ('Medium' if confidence_score >= 2 else 'Low')
        key = (re.sub(r'\W+', ' ', title.lower()).strip(), deadline)
        if key in seen:
            continue
        seen.add(key)
        candidates.append({
            'title': title,
            'subject': subject,
            'deadline': deadline or '',
            'type': task_type,
            'instructions': chunk,
            'confidence': confidence,
            'confidence_score': confidence_score,
            'date_note': date_phrase or ('No date detected' if not deadline else ''),
            'source_line': chunk
        })
    return candidates


@app.route('/')
def dashboard():
    with db() as conn:
        tasks = conn.execute('SELECT * FROM tasks ORDER BY CASE status WHEN "Pending" THEN 0 ELSE 1 END, deadline ASC').fetchall()
    total = len(tasks)
    completed = sum(1 for t in tasks if t['status'] == 'Completed')
    pending = total - completed
    today = datetime.date.today().isoformat()
    overdue = sum(1 for t in tasks if t['status'] != 'Completed' and t['deadline'] and t['deadline'] < today)
    return render_template('dashboard.html', tasks=tasks, total=total, completed=completed, pending=pending, overdue=overdue, today=today)


@app.route('/upload', methods=['POST'])
def upload_notice():
    file = request.files.get('notice')
    if not file or not file.filename:
        flash('Please select a PDF notice to upload.', 'error')
        return redirect(url_for('dashboard'))
    filename = secure_filename(file.filename)
    if not filename.lower().endswith('.pdf'):
        flash('Currently, only PDF notices are supported.', 'error')
        return redirect(url_for('dashboard'))
    if pymupdf is None:
        flash('PDF support is not installed. Install requirements first.', 'error')
        return redirect(url_for('dashboard'))
    safe_stored_name = f'{uuid.uuid4().hex}_{filename}'
    path = os.path.join(UPLOAD_DIR, safe_stored_name)
    file.save(path)
    try:
        doc = pymupdf.open(path)
        extracted = '\n'.join(page.get_text() for page in doc).strip()
        doc.close()
    except Exception:
        extracted = ''
    if not extracted:
        flash('No selectable text was found in this PDF. Scanned PDFs will need OCR in a later version.', 'error')
        return redirect(url_for('dashboard'))
    agent_mode = False
    agent_results = None
    if os.getenv('OPENAI_API_KEY', '').strip():
        try:
            from agents.pipeline import run_multi_agent_pipeline
            agent_results = run_multi_agent_pipeline(extracted)
            candidates = agent_results.get('candidates', [])
            agent_mode = True
            flash('Three AI agents completed notice understanding, task extraction, and verification. Please review all results.', 'success')
        except Exception as exc:
            candidates = extract_candidates(extracted)
            flash(f'AI agents could not complete ({type(exc).__name__}). Rule-based fallback was used instead.', 'error')
    else:
        candidates = extract_candidates(extracted)
        flash('AI API key not configured. Rule-based extraction was used. Configure the API key to enable the 3 AI agents.', 'error')
    return render_template('review_notice.html', filename=filename, extracted_text=extracted, candidates=candidates, source_filename=filename, agent_mode=agent_mode, agent_results=agent_results)


@app.route('/confirm-tasks', methods=['POST'])
def confirm_tasks():
    count = 0
    titles = request.form.getlist('title')
    subjects = request.form.getlist('subject')
    deadlines = request.form.getlist('deadline')
    types = request.form.getlist('task_type')
    instructions = request.form.getlist('instructions')
    selected = request.form.getlist('selected')
    source_filename = request.form.get('source_filename', '').strip() or 'Analyzed PDF notice'
    created = 0
    skipped = 0
    with db() as conn:
        for idx, title in enumerate(titles):
            if str(idx) not in selected or not title.strip():
                continue
            subject = subjects[idx].strip() if idx < len(subjects) and subjects[idx].strip() else 'General'
            deadline = deadlines[idx].strip() if idx < len(deadlines) else ''
            deadline = deadline or None
            instruction = instructions[idx].strip() if idx < len(instructions) else ''
            source = f'PDF notice: {source_filename}'
            duplicate = conn.execute('SELECT id FROM tasks WHERE lower(trim(title))=lower(trim(?)) AND COALESCE(deadline, "")=COALESCE(?, "")', (title.strip(), deadline)).fetchone()
            if duplicate:
                skipped += 1
                continue
            conn.execute('INSERT INTO tasks (title, subject, deadline, priority, status, source, instructions, task_type) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                         (title.strip(), subject, deadline, priority_for(deadline), 'Pending', source, instruction, types[idx].strip() if idx < len(types) and types[idx].strip() else 'Academic task'))
            created += 1
    flash(f'{created} task(s) added; {skipped} duplicate(s) skipped.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/add-task', methods=['POST'])
def add_task():
    title = request.form.get('title', '').strip()
    subject = request.form.get('subject', '').strip() or 'General'
    deadline = request.form.get('deadline', '').strip() or None
    instructions = request.form.get('instructions', '').strip()
    source = request.form.get('source', 'Manual entry')
    if not title:
        flash('Task title is required.', 'error')
        return redirect(url_for('dashboard'))
    with db() as conn:
        conn.execute('INSERT INTO tasks (title, subject, deadline, priority, status, source, instructions, task_type) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                    (title, subject, deadline, priority_for(deadline), 'Pending', source, instructions, 'Academic task'))
    flash('Task added successfully.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/toggle/<int:task_id>', methods=['POST'])
def toggle_task(task_id):
    with db() as conn:
        row = conn.execute('SELECT status FROM tasks WHERE id = ?', (task_id,)).fetchone()
        if row:
            new_status = 'Completed' if row['status'] != 'Completed' else 'Pending'
            conn.execute('UPDATE tasks SET status = ? WHERE id = ?', (new_status, task_id))
    return redirect(url_for('dashboard'))


@app.route('/delete/<int:task_id>', methods=['POST'])
def delete_task(task_id):
    with db() as conn:
        conn.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
    flash('Task deleted.', 'success')
    return redirect(url_for('dashboard'))


init_db()
if __name__ == '__main__':
    app.run(debug=True)
