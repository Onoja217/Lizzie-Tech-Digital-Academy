from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Enrollment, StudentProfile


class EnrollmentForm(forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ('name', 'email', 'phone', 'message')
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'Your full name'}),
            'email': forms.EmailInput(attrs={'placeholder': 'you@example.com'}),
            'phone': forms.TextInput(attrs={'placeholder': '+1 555 000 0000'}),
            'message': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Tell us what you would like to learn'}),
        }


class RegistrationForm(UserCreationForm):
    full_name = forms.CharField(max_length=120)
    email = forms.EmailField()
    phone = forms.CharField(max_length=30, required=False)
    course = forms.ModelChoiceField(queryset=None, required=False)

    class Meta:
        model = User
        fields = ('full_name', 'email', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from .models import Course
        self.fields['course'].queryset = Course.objects.filter(published=True)

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('A user with this email address already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        parts = self.cleaned_data['full_name'].strip().split(maxsplit=1)
        user.first_name = parts[0]
        user.last_name = parts[1] if len(parts) > 1 else ''
        user.email = self.cleaned_data['email'].lower()
        user.username = self.cleaned_data['email'].lower()
        user.is_active = False
        if commit:
            user.save()
            StudentProfile.objects.update_or_create(
                user=user,
                defaults={'phone': self.cleaned_data['phone']},
            )
        return user


class VerificationResendForm(forms.Form):
    email = forms.EmailField()


class ProfileForm(forms.ModelForm):
    full_name = forms.CharField(max_length=120)

    class Meta:
        model = StudentProfile
        fields = ('phone', 'bio')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['full_name'].initial = self.instance.user.get_full_name()


class ContactForm(forms.Form):
    name = forms.CharField(max_length=120)
    email = forms.EmailField()
    subject = forms.CharField(max_length=160)
    message = forms.CharField(widget=forms.Textarea(attrs={'rows': 6}))
