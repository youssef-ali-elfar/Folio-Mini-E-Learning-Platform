from django import forms

from .models import Course, Lesson


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ["title", "category", "summary"]
        widgets = {"summary": forms.Textarea(attrs={"rows": 4})}


class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ["title", "body", "video_url"]
        help_texts = {"video_url": "Optional. Link to a video using HTTP or HTTPS."}
        widgets = {"body": forms.Textarea(attrs={"rows": 8})}


class AdminLessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = "__all__"

    def clean_position(self):
        position = self.cleaned_data["position"]
        # Django skips composite checks involving the read-only course on edit.
        if self.instance.pk:
            siblings = self.instance.course.lessons.exclude(pk=self.instance.pk)
            if siblings.filter(position=position).exists():
                raise forms.ValidationError("Another lesson already uses this position.")
        return position
