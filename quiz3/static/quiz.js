document.addEventListener('DOMContentLoaded', () => {
  // read params
  const params = new URLSearchParams(window.location.search);
  const category = params.get('category') || '';
  const total = params.get('total') || 10;

  const startUrlBase = document.getElementById('quizApp').dataset.startUrl;
  const startUrl = startUrlBase + (category ? '?category=' + category + '&total=' + total : '?total=' + total);

  const qText = document.getElementById('qText');
  const qNumber = document.getElementById('qNumber');
  const choicesList = document.getElementById('choicesList');
  const timerBar = document.getElementById('timerBar');
  const scoreEl = document.getElementById('score');
  const resultArea = document.getElementById('resultArea');
  const questionArea = document.getElementById('questionArea');
  const downloadCSV = document.getElementById('downloadCSV');
  const downloadPDFLink = document.getElementById('downloadPDF');

  let current = null;
  let timerInterval = null;
  let score = 0;
  let answers = [];
  let lastServerResultId = null;

  async function startQuiz() {
    const res = await fetch(startUrl);
    const data = await res.json();
    if (data.error) { alert(data.error); return; }
    document.getElementById('categoryName').innerText = data.category || 'All';
    loadQuestion(data.first_question_url);
  }

  async function loadQuestion(url) {
    clearTimer();
    const res = await fetch(url);
    if (!res.ok) return showResults();
    const q = await res.json();
    current = q;
    renderQuestion(q);
    startTimer(q.time_limit || 20, () => handleTimeout(q.id));
  }

  function renderQuestion(q) {
    qNumber.innerText = `Q ${q.number} / ${q.total}`;
    qText.innerHTML = q.text;
    const qImg = document.getElementById('qImage');
    if (q.image) { qImg.src = q.image; qImg.style.display = 'block'; } else qImg.style.display = 'none';
    choicesList.innerHTML = '';
    q.choices.forEach(c => {
      const li = document.createElement('li');
      li.className = 'choice fade-in';
      li.dataset.choiceId = c.id;
      li.innerHTML = `<div>${c.text}</div>`;
      li.addEventListener('click', () => submitAnswer(q.id, c.id, li));
      choicesList.appendChild(li);
    });
    questionArea.classList.add('fade-in');
    resultArea.classList.add('invisible');
    downloadPDFLink.style.display = 'none';
  }

  function startTimer(seconds, onExpire) {
    timerBar.style.transform = 'scaleX(1)';
    const start = Date.now();
    timerInterval = setInterval(() => {
      const elapsed = (Date.now() - start) / 1000;
      const frac = Math.max(0, 1 - elapsed / seconds);
      timerBar.style.transform = `scaleX(${frac})`;
      if (elapsed >= seconds) {
        clearTimer();
        onExpire();
      }
    }, 80);
  }

  function clearTimer() {
    if (timerInterval) clearInterval(timerInterval);
    timerInterval = null;
  }

  async function submitAnswer(questionId, choiceId, liEl) {
    document.querySelectorAll('.choices li').forEach(n => n.style.pointerEvents = 'none');
    const res = await fetch(`/api/submit/`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({question: questionId, choice: choiceId})
    });
    const data = await res.json();
    if (data.correct) {
      liEl.classList.add('choice-correct');
      score += data.points || 1;
    } else {
      liEl.classList.add('choice-wrong');
      const correctEl = Array.from(document.querySelectorAll('.choices li')).find(x=>x.dataset.choiceId==data.correct_choice_id);
      if (correctEl) correctEl.classList.add('choice-correct');
    }
    scoreEl.innerText = score;
    answers.push({questionId, choiceId, correct: data.correct});
    clearTimer();
    setTimeout(() => {
      if (data.next) loadQuestion(data.next);
      else finalizeResults();
    }, 700);
  }

  async function handleTimeout(questionId) {
    const res = await fetch(`/api/submit/`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({question: questionId, choice: null})
    });
    const data = await res.json();
    answers.push({questionId, choiceId: null, correct: false});
    if (data.next) loadQuestion(data.next);
    else finalizeResults();
  }

  function finalizeResults() {
    questionArea.classList.add('invisible');
    resultArea.classList.remove('invisible');
    document.getElementById('summary').innerHTML = `<p>Final Score: <strong>${score}</strong></p><p>Answered: ${answers.length}</p>`;
    // last result id (saved server-side) might be available in session via redirect -- we attempt to fetch session key
    // The server stores last_result_id in session. We'll try to fetch it via a lightweight call:
    fetch('/api/last_result_id/').then(r => r.json()).then(d => {
      if (d.result_id) {
        lastServerResultId = d.result_id;
        downloadPDFLink.href = `/export/pdf/${lastServerResultId}/`;
        downloadPDFLink.style.display = 'inline-block';
      }
    }).catch(()=>{});
  }

  downloadCSV.addEventListener('click', () => {
    if (!answers.length) return;
    let csv = 'question_id,choice_id,correct\n';
    answers.forEach(a => csv += `${a.questionId},${a.choiceId ?? ''},${a.correct}\n`);
    const blob = new Blob([csv], {type: 'text/csv;charset=utf-8;'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'quiz_results.csv'; document.body.appendChild(a); a.click();
    a.remove(); URL.revokeObjectURL(url);
  });

  // small util not needed for no-auth CSRF because endpoint is csrf_exempt; included for future
  function getCookie(name) {
    const v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
    return v ? v.pop() : '';
  }

  startQuiz();
});
