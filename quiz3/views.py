from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse, HttpResponse, HttpResponseBadRequest, FileResponse
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from .models import Question, Choice, Category, Result
import random, json
from io import BytesIO
from reportlab.pdfgen import canvas
import uuid

# Helper to get or create a session id
def get_session_id(request):
    sid = request.session.get('anon_session_id')
    if not sid:
        sid = str(uuid.uuid4())
        request.session['anon_session_id'] = sid
    return sid

# ----- Pages -----
def home(request):
    categories = Category.objects.all()
    return render(request, 'home.html', {'categories': categories})

def quiz_page(request):
    # single-page app; query params may include category and total
    return render(request, 'quiz.html')

def dashboard(request):
    # show recent results for this session
    sid = get_session_id(request)
    recent = Result.objects.filter(session_id=sid).order_by('-created_at')[:20]
    return render(request, 'dashboard.html', {'recent': recent})

def leaderboard(request):
    # top results across all sessions by score desc, then recent
    top = Result.objects.select_related('category').order_by('-score', '-created_at')[:50]
    return render(request, 'leaderboard.html', {'top': top})

def view_result(request, result_id):
    r = get_object_or_404(Result, pk=result_id)
    return render(request, 'result.html', {'result': r})

# ----- API -----
def api_start_quiz(request):
    """
    GET params:
      - category (optional): id
      - total (optional): num questions
    Saves a random sequence in session: quiz_sequence, quiz_index, quiz_answers
    """
    cat_id = request.GET.get('category')
    total_desired = int(request.GET.get('total', 10))
    qs = Question.objects.all()
    if cat_id:
        qs = qs.filter(category_id=cat_id)
    total_available = qs.count()
    if total_available == 0:
        return JsonResponse({'error': 'No questions found'}, status=404)
    qids = list(qs.values_list('id', flat=True))
    random.shuffle(qids)
    selected = qids[:min(total_desired, total_available)]
    request.session['quiz_sequence'] = selected
    request.session['quiz_index'] = 0
    request.session['quiz_answers'] = []
    # return first question url
    first_qid = selected[0]
    return JsonResponse({
        'first_question_url': reverse('quiz:get_question', args=[first_qid]),
        'category': qs.first().category.name if qs.first() and qs.first().category else None,
        'total': len(selected)
    })

def get_question(request, qid):
    q = get_object_or_404(Question, pk=qid)
    choices = list(q.choices.values('id', 'text'))
    random.shuffle(choices)
    seq = request.session.get('quiz_sequence')
    number = 1
    total = len(seq) if seq else Question.objects.count()
    if seq:
        try:
            number = seq.index(q.id) + 1
        except ValueError:
            number = 1
    return JsonResponse({
        'id': q.id,
        'text': q.text,
        'image': q.image.url if q.image else None,
        'choices': choices,
        'time_limit': q.time_limit,
        'number': number,
        'total': total
    })

@csrf_exempt
@require_POST
def api_submit(request):
    """
    JSON body: {question: qid, choice: cid or null}
    Returns: {correct, correct_choice_id, next (url or null), points}
    """
    try:
        data = json.loads(request.body.decode())
    except Exception:
        return HttpResponseBadRequest('invalid json')
    qid = data.get('question')
    cid = data.get('choice', None)
    if not qid:
        return HttpResponseBadRequest('question id required')
    q = get_object_or_404(Question, pk=qid)
    correct_choice = q.choices.filter(is_correct=True).first()
    is_correct = False
    if cid:
        try:
            c = q.choices.get(pk=cid)
            is_correct = bool(c.is_correct)
        except Choice.DoesNotExist:
            is_correct = False

    # record in session answers
    answers = request.session.get('quiz_answers', [])
    answers.append({'question_id': qid, 'choice_id': cid, 'correct': is_correct})
    request.session['quiz_answers'] = answers

    # advance sequence
    seq = request.session.get('quiz_sequence', [])
    idx = request.session.get('quiz_index', 0)
    # if current index points to this qid, increment
    if seq and idx < len(seq) and seq[idx] == qid:
        request.session['quiz_index'] = idx + 1
    else:
        # try to find and set
        try:
            pos = seq.index(qid)
            request.session['quiz_index'] = pos + 1
        except ValueError:
            pass

    next_url = None
    if seq and request.session.get('quiz_index', 0) < len(seq):
        next_qid = seq[request.session['quiz_index']]
        next_url = reverse('quiz:get_question', args=[next_qid])

    # if finished, persist Result
    if seq and request.session.get('quiz_index', 0) >= len(seq):
        answers = request.session.get('quiz_answers', [])
        score = sum(1 for a in answers if a.get('correct'))
        total_qs = len(seq)
        # find category if uniform; else None
        category = None
        try:
            first_q = Question.objects.get(pk=seq[0])
            category = first_q.category
        except Question.DoesNotExist:
            category = None
        sid = get_session_id(request)
        r = Result.objects.create(
            session_id=sid,
            score=score,
            total_questions=total_qs,
            category=category,
            details=answers
        )
        # clear sequence tracking but keep answers maybe
        request.session['quiz_sequence'] = []
        request.session['quiz_index'] = 0
        request.session['last_result_id'] = r.id
        next_url = None

    return JsonResponse({
        'correct': is_correct,
        'correct_choice_id': correct_choice.id if correct_choice else None,
        'next': next_url,
        'points': 1 if is_correct else 0
    })

# ----- Exports -----
def export_results_csv(request, result_id):
    r = get_object_or_404(Result, pk=result_id)
    rows = ["question_id,choice_id,correct"]
    for d in r.details:
        rows.append(f"{d.get('question_id')},{d.get('choice_id') or ''},{d.get('correct')}")
    csv_content = "\n".join(rows)
    return HttpResponse(csv_content, content_type='text/csv', headers={
        'Content-Disposition': f'attachment; filename="quiz_result_{r.id}.csv"'
    })

def export_results_pdf(request, result_id):
    r = get_object_or_404(Result, pk=result_id)
    buf = BytesIO()
    p = canvas.Canvas(buf, pagesize=(595, 842))  # A4-ish
    p.setFont("Helvetica-Bold", 16)
    p.drawString(40, 800, "Quiz Result")
    p.setFont("Helvetica", 12)
    p.drawString(40, 780, f"Session: {r.session_id[:8]}")
    p.drawString(40, 760, f"Score: {r.score} / {r.total_questions}")
    p.drawString(40, 740, f"Category: {r.category.name if r.category else 'All'}")
    p.drawString(40, 720, f"Date: {r.created_at.strftime('%Y-%m-%d %H:%M')}")
    p.drawString(40, 700, "Details:")
    y = 680
    for d in r.details:
        if y < 80:
            p.showPage()
            y = 800
        qid = d.get('question_id')
        correct = d.get('correct')
        choice = d.get('choice_id') or '-'
        p.drawString(50, y, f"Q {qid} — choice: {choice} — {'✔' if correct else '✖'}")
        y -= 18
    p.showPage()
    p.save()
    buf.seek(0)
    return FileResponse(buf, as_attachment=True, filename=f'quiz_result_{r.id}.pdf')
