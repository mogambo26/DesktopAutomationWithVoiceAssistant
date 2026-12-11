"""Core local handlers; native and external actions are registered by their adapters."""
from datetime import datetime
from time import time

from app.i18n import strings
from app.nlu.parser import safe_calc
from .engine import Registry
from .model import Execution, Origin, Outcome, Risk, Slot, Spec
from .storage import Storage


def register_core(registry: Registry, storage: Storage) -> None:
    local = frozenset({Origin.TEXT, Origin.VOICE, Origin.WAKE})
    readonly = local | {Origin.AI, Origin.API}

    def register(name, fn, schema=None, risk=Risk.LOW, origins=local):
        registry.register(Spec(name, risk, schema or {}, fn, origins))

    def localized(ctx, en, hi, mr):
        return Outcome('done', {'en':en, 'hi':hi, 'mr':mr}[ctx.language])

    def add(kind, key):
        def run(ctx, args):
            if not storage.add(kind, args[key]):
                return Outcome('denied')
            return localized(ctx, 'Saved locally.', 'स्थानीय रूप से सहेजा।', 'स्थानिकरीत्या जतन केले.')
        return run

    def show(kind):
        def run(ctx, args):
            return Outcome('done', '\n'.join(storage.list(kind))) if kind != 'fact' or storage.enabled('memory', True) else Outcome('denied')
        return run

    def clear(kind):
        def run(ctx, args):
            storage.clear(kind)
            return localized(ctx, 'Cleared.', 'साफ़ किया।', 'साफ केले.')
        return run

    def schedule(ctx, args):
        storage.schedule(time() + args['duration'], args.get('text', ''))
        return localized(ctx, 'Timer set.', 'टाइमर लगा दिया।', 'टायमर लावला.')

    def cancel(ctx, args):
        return Outcome('done', str(storage.cancel_all()))

    register('notes.add', add('note','text'), {'text':Slot(str)})
    register('notes.list', show('note'))
    register('notes.clear', clear('note'), risk=Risk.HIGH)
    register('memory.remember', add('fact','fact'), {'fact':Slot(str)})
    register('memory.show', show('fact'))
    register('memory.forget', clear('fact'), risk=Risk.HIGH)
    duration = Slot(int, minimum=1, maximum=365*86400)
    register('timer.set', schedule, {'duration':duration})
    register('reminder.set', schedule, {'duration':duration, 'text':Slot(str)})
    register('timer.cancel', cancel)
    def calculate(_ctx, args):
        value = safe_calc(args['expr'])
        return Outcome('invalid') if value is None else Outcome('done', str(value))

    register('info.calc', calculate, {'expr':Slot(str)}, origins=local)
    register('info.time', lambda _c,_a: Outcome('done', datetime.now().strftime('%H:%M')), origins=readonly)
    register('info.date', lambda _c,_a: Outcome('done', datetime.now().date().isoformat()), origins=readonly)
    register('assistant.about', lambda c,_a: localized(c, 'Sutradhar desktop assistant.', 'सूत्रधार डेस्कटॉप सहायक।', 'सूत्रधार डेस्कटॉप सहाय्यक.'), origins=readonly)
    register('assistant.thanks', lambda c,_a: localized(c, 'You’re welcome.', 'आपका स्वागत है।', 'आपले स्वागत आहे.'))
    register('assistant.greet', lambda c,_a: localized(c, 'Hello!', 'नमस्ते!', 'नमस्कार!'))
    register('assistant.help', lambda c,_a: Outcome('done', '\n'.join(strings.echo_template(name,c.language) for name,spec in registry.actions.items() if spec.handler)))
