from modeltranslation.translator import register, TranslationOptions
from .models import News, Library

@register(News)
class NewsTranslationOptions(TranslationOptions):
    fields = ('title', 'description')

@register(Library)
class LibraryTranslationOptions(TranslationOptions):
    fields = ('title',)
