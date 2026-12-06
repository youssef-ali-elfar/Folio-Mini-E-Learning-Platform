from django import forms

from .models import Quiz


class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ["title", "instructions"]


class QuestionForm(forms.Form):
    prompt = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}))
    position = forms.IntegerField(min_value=1)
    options = forms.CharField(label="Answer choices", widget=forms.Textarea(attrs={"rows": 5}),
                              help_text="Enter one choice per line in display order.")
    key = forms.IntegerField(label="Correct choice number", min_value=1,
                             help_text="The first choice is number 1.")

    def clean_options(self):
        options = [line.strip() for line in self.cleaned_data["options"].splitlines()]
        if any(not text or len(text) > 500 for text in options):
            raise forms.ValidationError("Each line needs a choice of 1 to 500 characters.")
        return options

    def clean(self):
        data = super().clean()
        if "options" in data and data.get("key", 0) > len(data["options"]):
            self.add_error("key", "Select a choice number from the list.")
        return data


class AnswerForm(forms.Form):
    """Build the form using only the public prompts, choice IDs and text."""
    def __init__(self, questions, data=None):
        super().__init__(data)
        for question in questions:
            self.fields[f"q_{question.pk}"] = forms.TypedChoiceField(
                label=question.prompt, coerce=int, widget=forms.RadioSelect,
                choices=[(choice.pk, choice.text) for choice in question.choices.all()],
            )

    def clean(self):
        data = super().clean()
        metadata = {"action", "token", "csrfmiddlewaretoken", "correct_count", "question_count", "score"}
        if set(self.data) - self.fields.keys() - metadata:
            raise forms.ValidationError("Unexpected answer fields were submitted.")
        for name in self.fields:
            if len(self.data.getlist(name)) > 1:
                self.add_error(name, "Submit exactly one choice.")
        return data
