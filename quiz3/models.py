from django.db import models
import uuid

class Category(models.Model):
    name = models.CharField(max_length=120, unique=True)

    def __str__(self):
        return self.name

class Question(models.Model):
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL)
    text = models.TextField()
    image = models.ImageField(upload_to='question_images/', null=True, blank=True)
    time_limit = models.PositiveIntegerField(default=20)  # seconds
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.text[:80]

class Choice(models.Model):
    question = models.ForeignKey(Question, related_name='choices', on_delete=models.CASCADE)
    text = models.CharField(max_length=400)
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.text[:60]}{' (✓)' if self.is_correct else ''}"

class Result(models.Model):
    """
    Store anonymous attempts using a session_id (UUID string).
    details: list of {question_id, choice_id, correct}
    """
    session_id = models.CharField(max_length=64, db_index=True)
    score = models.IntegerField()
    total_questions = models.IntegerField()
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    details = models.JSONField(default=list)

    def __str__(self):
        return f"{self.session_id[:8]} - {self.score}/{self.total_questions} - {self.created_at:%Y-%m-%d %H:%M}"
