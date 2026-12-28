"""One real learner journey across two independent work samples, two budgets and journal restoration.
No API seeding, fixture import, direct app hooks, storage writes or fabricated scores.
python tests/learner_journey_browser.py [--chromium PATH] [--evidence DIR]
"""
from argparse import ArgumentParser
import json,re
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright
from browser_flow import local_server

class Visits:
    """Count deliberate operations, separating buttons, data choices and system actions.
    A native select or multi-character field is one choice, not a physical click count."""
    def __init__(self):self.actions=[];self.stage='';self.note=''
    def add(self,kind,name):self.actions.append({'stage':self.stage,'type':kind,'what':name})
    def click(self,loc,label):self.add('przycisk',label);loc.click()
    def check(self,loc,label):self.add('wybór',label);loc.check()
    def select(self,loc,value,label):self.add('wybór',label);loc.select_option(value)
    def fill(self,loc,value,label):self.add('wpis',label);loc.fill(value)
    def dialog(self,d):self.add('potwierdzenie',d.message);d.accept()

def main(browser,base,width,folder):
    c=browser.new_context(viewport={'width':width,'height':900 if width>800 else 844},accept_downloads=True,locale='pl-PL')
    p=c.new_page();p.set_default_timeout(9500);events=[];errors=[];foreign=[];bad=[]
    visits=Visits();p.on('dialog',visits.dialog);p.on('pageerror',lambda e:errors.append(str(e)))
    shots=[]
    def req(r):
        loc=urlsplit(r.url)
        if loc.scheme.startswith('http') and loc.netloc!=urlsplit(base).netloc:foreign.append(r.url)
        if r.method=='POST':events.append((loc.path,r.post_data_json))
    p.on('request',req);p.on('response',lambda r:bad.append([r.status,r.url]) if r.status>=400 else None)
    button=lambda name:p.get_by_role('button',name=name,exact=True)
    by=lambda s:p.locator(s)
    def click(sel,caption=None):
        loc=by(sel)
        visits.click(loc,caption if caption is not None else loc.first.inner_text().strip())
    def press(name):visits.click(button(name),name)
    def http(path):return [body for route,body in events if path==route]
    def shot(name,scope=None):
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),name
        if folder:
            file=folder/f'{width}-journey-{name}.png'
            if scope: by(scope).screenshot(path=str(file),animations='disabled')
            else:p.screenshot(path=str(file),animations='disabled')
            shots.append(file.name)
    def trial():press('Otwórz próbę: kontrola wymiaru')
    def export_user():
        with p.expect_download() as e:click('#export-plan','Pobierz plik')
        f=e.value
        return json.loads(Path(f.path()).read_text(encoding='utf-8'))
    try:
        # Start from the application itself with no synthetic seeded source file.
        p.goto(base,wait_until='networkidle');expect(button('Otwórz próbę: kontrola wymiaru')).to_be_visible()
        assert not http('/api/learning-progress') and not http('/api/study-week')
        shot('01-pracownia')
        visits.stage='1. Pierwsza osobista próba i zachowanie wyniku'
        trial();visits.check(p.get_by_role('radio',name='C',exact=True),'C · ocena pierwszego wymiaru')
        press('Podsumuj teraz');press('Zapisz tę próbę w historii')
        expect(button('Zapisano w historii')).to_be_disabled()
        shot('02-pierwszy-wynik')
        visits.stage='2. Nowa, niezależna próba i zadanie'
        press('Nowa próba');press('Wstęp');trial()
        assert not p.get_by_role('radio',name='C',exact=True).is_checked(),'nowa próba dziedziczy stare odpowiedzi'
        visits.check(p.get_by_role('radio',name='C',exact=True),'C · pierwszy pomiar w nowej próbie')
        press('Dalej')
        radios=p.get_by_role('radio');expect(radios.first).to_be_visible()
        second_question=by('#assessment h2[data-focus]').inner_text()
        visits.check(radios.first,'Wybieram odpowiedź na drugą próbkę z tego obszaru')
        press('Podsumuj teraz');press('Zapisz tę próbę w historii');expect(button('Zapisano w historii')).to_be_disabled()
        suggestion=by('[data-assign]:visible').first;task_id=suggestion.get_attribute('data-assign')
        visits.click(suggestion,'Dodaj rzeczywistą propozycję do planu')
        expect(by(f'.plan-card[data-plan-task="{task_id}"]')).to_be_visible()
        expect(by('#history-section .pm-history-row')).to_have_count(2)
        task_title=by('.plan-card h3').inner_text();shot('03-zadanie')
        visits.stage='3. Odczyt różnicy pomiędzy zapisami'
        click('[data-week-jump=history]','Historia prób · skrót');click('[data-progress-open]','Porównaj zapisy')
        visits.select(by('[data-progress-before]'),'0','Wcześniejszy realny zapis')
        visits.select(by('[data-progress-after]'),'1','Późniejszy realny zapis')
        assert not http('/api/learning-progress')
        click('[data-progress-submit]','Pokaż porównanie');expect(by('[data-progress-result]')).to_be_visible()
        default_area=by('[data-progress-detail]').get_attribute('data-progress-detail')
        default_unanswered=bool(by('[data-progress-unanswered]').count())
        shot('04-pierwszy-odczyt','[data-progress]')
        assert default_area=='precision' and not default_unanswered,'Przy dwóch pomiarach Precyzji pokazano najpierw inne, puste dane.'
        pane=by('[data-progress-detail=precision]')
        expect(pane.locator('figcaption')).to_contain_text('Wykonane próby')
        expect(pane.locator('.pg-value')).to_have_text(['1','2'])
        use=http('/api/learning-progress');assert len(use)==1 and set(use[0])=={'previous','current'} and 'history' not in use[0]
        for key in ('previous','current'):
            assert set(use[0][key])=={'bank_version','method_version','skills'} and all(set(x)=={'id','attempted','total','correct'} for x in use[0][key]['skills'])
        chart_nums=pane.locator('.pg-value').all_text_contents()
        shot('05-rzeczywista-roznica','[data-progress]')
        visits.stage='4. Mój budżet A'
        click('[data-week-jump=week]','Tydzień nauki · skrót');click('[data-week-open]','Rozplanuj tydzień')
        task=by(f'[data-week-task="{task_id}"]');title=task.locator('..').inner_text()
        duration=int(re.search(r'(\d+) min',title).group(1));onsite=bool(re.search(r'\bstanowisko\b',task.locator('..').locator('small').inner_text()))
        visits.check(task,task_title);click('[data-week-continue]','Dalej: wybierz dni')
        date=by('[data-week-start]').input_value()
        visits.check(by('[data-week-include]'),'Uwzględnij dzisiejszy dzień')
        visits.fill(by('[data-week-minutes]'),str(duration-5),'Budżet A: o 5 min krótszy od katalogowego zadania')
        if onsite:visits.check(by('[data-week-onsite]'),'Jawny dostęp do stanowiska')
        assert not http('/api/study-week')
        click('[data-week-submit]','Pokaż propozycję');expect(by('[data-week-result]')).to_be_visible()
        expect(by(f'[data-week-conflict="{task_id}"]')).to_be_visible();expect(by('[data-week-scheduled]')).to_have_count(0)
        visits.stage='5. Wariant B i porównanie efektu'
        click('[data-week-alternative]','Sprawdź inny budżet');expect(by('[data-week-submit]')).to_be_disabled()
        visits.fill(by('[data-week-minutes]'),str(duration),'Budżet B: czas pełnej sesji')
        click('[data-week-submit]','Porównaj z wariantem A')
        expect(by('[data-week-comparison]')).to_be_visible()
        expect(by(f'[data-week-scheduled="{task_id}"]')).to_be_visible()
        expect(by('[data-week-comparison] tbody tr:first-child td').first).to_have_text('0')
        expect(by('[data-week-comparison] tbody tr:last-child td').first).to_have_text('1')
        click('[data-week-comparison] summary','Co zmieniło się dla zadań?')
        expect(by(f'[data-week-shift="{task_id}"]')).to_have_text(task_title)
        assert len(http('/api/study-week'))==2 and all(r['entries']==http('/api/study-week')[0]['entries'] for r in http('/api/study-week'))
        shot('06-dwa-budzety','[data-study-week]')
        visits.stage='6. Wizyta w Teczce i powrót'
        click('#lab','Lab');click('[data-cbk-enter]','Teczki robocze')
        expect(by('.cbk-hero h2')).to_be_visible()
        # The independent casebook suite solves the cases; here inspect a real
        # source only, then leave without grading it or substituting a task.
        row=by('.cbk-source input[name=cbk-record]').first
        expect(row).to_be_visible();visits.check(row,'Wybieram pierwszy wiersz w rzeczywistym arkuszu Teczki')
        expect(row).to_be_checked();expect(by('[data-cbk-next]')).to_be_enabled()
        assert not http('/api/casebook/weigh/check')
        shot('07-wizyta-w-teczce')
        click('#plan','Mój plan')
        expect(by(f'.plan-card[data-plan-task="{task_id}"]')).to_be_visible();expect(by('#history-section .pm-history-row')).to_have_count(2)
        expect(by('[data-week-result]')).to_have_count(0);expect(by('[data-progress-result]')).to_have_count(0)
        assert len(http('/api/study-week'))==2 and len(http('/api/learning-progress'))==1
        visits.stage='7. Eksport, świeża karta i odtworzenie V3'
        archive=export_user()
        assert archive['version']==3 and set(archive['entries'])=={task_id}
        assert not archive['entries'][task_id]['done'] and archive['entries'][task_id]['due'] is None
        a,b=archive['history']['attempts'];assert a['attempt_id']!=b['attempt_id']
        assert sum(x['attempted'] for x in a['skills'])==1 and sum(x['attempted'] for x in b['skills'])==2
        assert a['bank_version']==b['bank_version'] and a['method_version']==b['method_version']
        draft=archive['assessment_draft'];assert len(draft['answers']['samples'])==2 and draft['saved_snapshot_id']==b['attempt_id']
        assert all(w not in json.dumps(archive) for w in ['study-week.v1','progress.v1','best_day','cbk-source'])
        visits.add('przeglądarka','Odśwież stronę');p.reload(wait_until='networkidle');click('#plan','Mój plan po odświeżeniu')
        expect(by('#history-section .pm-history-row')).to_have_count(0);expect(by('[data-study-week]')).to_have_count(0)
        # Native picker path is exercised, rather than directly writing data to the app.
        with p.expect_file_chooser() as picker:click('#import-plan','Wczytaj plik')
        visits.add('plik','Wskaż własny eksport V3')
        with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/plan/restore-v3') as restored:
            picker.value.set_files({'name':'moj-dziennik.json','mimeType':'application/json','buffer':json.dumps(archive,ensure_ascii=False).encode()})
        assert restored.value.ok;expect(by('#notice')).to_contain_text('Wczytano')
        expect(by('#history-section .pm-history-row')).to_have_count(2)
        expect(by('[data-week-open]')).to_be_visible();expect(by('[data-progress-open]')).to_be_visible()
        assert len(http('/api/study-week'))==2 and len(http('/api/learning-progress'))==1
        restore_payload=http('/api/plan/restore-v3')[-1]
        assert 'history' not in restore_payload and 'detached_drafts' not in restore_payload
        shot('08-przywrocony-plan')
        # Separate audit observation, not a step required to complete the user journey.
        visits.stage='Kontrola techniczna (nie licz do drogi użytkownika)'
        assert export_user()==archive and not errors and not bad and not foreign,(errors,bad,foreign)
        assert not c.cookies() and p.evaluate('localStorage.length+sessionStorage.length')==0
        result={'width':width,'checked':'Chromium, publiczne UI i lokalny FastAPI','task':{'id':task_id,'title':task_title,'minutes':duration,'onsite':onsite},
            'sample2_heading':second_question,'saved_attempts':2,'first_area':default_area,'first_area_unanswered':default_unanswered,
            'selected_area':'precision','attempted_values':chart_nums,'budget':{'A_minutes':duration-5,'B_minutes':duration,'A_tasks':0,'B_tasks':1},
            'posts':{'progress':1,'week':2,'restore_v3':1},'journal_version':3,'restored_equal':True,
            'stages':{},'actions':visits.actions,'screenshots':shots}
        for action in visits.actions:
            s=result['stages'].setdefault(action['stage'],{});s[action['type']]=s.get(action['type'],0)+1
        if folder:(folder/f'{width}-journey.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print(f"OK {width}: dwa odrębne wyniki 1→2 wykonane, A={duration-5}, B={duration} min, źródła teczki, pełny powrót V3; pierwszy obszar: {default_area} ({default_unanswered=}).",flush=True)
    except Exception:
        if folder:
            p.screenshot(path=str(folder/f'{width}-failure.png'))
            (folder/f'{width}-failure.txt').write_text(p.locator('body').aria_snapshot(),encoding='utf-8')
            (folder/f'{width}-failure-actions.json').write_text(json.dumps(visits.actions,ensure_ascii=False))
        raise
    finally:c.close()

if __name__=='__main__':
    a=ArgumentParser(description=__doc__);a.add_argument('--chromium');a.add_argument('--evidence',type=Path);a.add_argument('--width',nargs='+',type=int,default=[390,768,1440]);opts=a.parse_args()
    if opts.evidence:opts.evidence.mkdir(parents=True,exist_ok=True)
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=opts.chromium or None)
        try:
            for w in opts.width:main(browser,base,w,opts.evidence)
        finally:browser.close()
