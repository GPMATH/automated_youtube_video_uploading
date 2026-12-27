#!/usr/bin/env python3
"""Deterministic editorial preflight, not legal advice or a YPP eligibility test."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'episodes/daily'))
from quality import manifest_digest, load_episode, validate_fast  # canonical review-independent digest

POLICY_START = date(2026, 12, 27)
ID = re.compile(r'\d{4}-\d{2}-\d{2}(?:-\d{4})?\Z')
SHA = re.compile(r'[a-f0-9]{64}\Z')
META = ('topic', 'hook_style', 'structure', 'visual_style', 'narrator_id', 'delivery', 'thesis')
CHECKS = ('original_research_and_commentary', 'rights_and_traceability',
          'meaningful_visual_transformation', 'channel_variation_and_inventory', 'narration_and_delivery')
KINDS = {'context', 'comparison', 'mechanism', 'callout'}
MAX_HISTORY = 30
# Editing-style targets. Advice for Shorts, still required for documentaries.
STYLE = {'shot_duration', 'faux_cut', 'editorial_metadata', 'internal_source_overlap'}


def read_json(path):
    obj = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(obj, dict):
        raise ValueError(f'Expected JSON object: {path.name}')
    return obj


def sha_file(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def text_ok(value, max_len=2000):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= max_len


def num(value):
    return type(value) in (float, int) and math.isfinite(value)


def url_ok(value):
    if not text_ok(value, 2000):
        return False
    p = urlsplit(value)
    return p.scheme == 'https' and bool(p.hostname) and p.username is None and p.password is None


def norm(value):
    return ' '.join(re.findall(r"[a-z0-9]+(?:'[a-z]+)?", str(value).lower().replace('’', "'").replace('#shorts', '')))


def ngrams(value, n=3):
    words = norm(value).split()
    return {tuple(words[i:i+n]) for i in range(len(words)-n+1)}


def jac(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def hook_script(script):
    return ' '.join(norm(script).split()[:12])


def hook_pattern(script):
    # Heuristic: prompts or hook phrasing alone don't determine originality.
    s = hook_script(script)
    if re.match(r"(?:these|this|that|those|it)\b.{0,60}\b(?:aren't|isn't|are not|is not|wasn't|weren't)\b", s):
        return 'visual-negation'
    if re.match(r'(?:imagine|picture|suppose)\b', s):
        return 'imagine'
    if re.match(r'(?:why|how|what|where|when|who|could|can|did|ever wonder)\b', s):
        return 'question'
    if re.match(r'(?:in|on|at)\s+\d', s):
        return 'date-or-place'
    return 'other'


def iso_id(m):
    episode_id = m.get('id')
    if not isinstance(episode_id, str) or not ID.fullmatch(episode_id):
        raise ValueError('Invalid episode id; use YYYY-MM-DD or YYYY-MM-DD-HHMM')
    return episode_id, date.fromisoformat(episode_id[:10])


def load_units(root, m):
    episode_id, _ = iso_id(m)
    if 'chapters' not in m:
        return [('short', m)]
    chapters = m['chapters']
    if not isinstance(chapters, list) or not chapters:
        raise ValueError('Documentary chapter list missing')
    units = []
    for i, ref in enumerate(chapters, 1):
        expected = f'episodes/documentaries/chapters/{episode_id}/{i:02d}.json'
        if not isinstance(ref, dict) or ref.get('path') != expected:
            raise ValueError(f'Invalid chapter reference {i}')
        p = root / expected
        if sha_file(p) != ref.get('sha256'):
            raise ValueError(f'Chapter SHA changed: {expected}')
        units.append((f'chapter{i:02d}', read_json(p)))
    return units


def extract(m, units):
    spans = []
    scripts = []
    for unit, c in units:
        scripts.append(str(c.get('script', '')))
        sources = c.get('sources', [])
        if not isinstance(sources, list):
            continue
        for i, shot in enumerate(c.get('shots', [])):
            if not isinstance(shot, dict):
                continue
            si, start, dur = shot.get('source'), shot.get('start'), shot.get('duration')
            if type(si) is not int or not 0 <= si < len(sources) or not isinstance(sources[si], dict) or not num(start) or not num(dur) or start < 0 or dur <= 0:
                continue
            h = sources[si].get('sha256')
            if isinstance(h, str) and SHA.fullmatch(h):
                spans.append((h, float(start), float(start+dur)))
    return {'id':m['id'], 'format':'documentary' if 'chapters' in m else 'short', 'title':str(m.get('title','')),
            'script':' '.join(scripts), 'spans':spans, 'editorial':m.get('editorial', {}) if isinstance(m.get('editorial'), dict) else {}}


def merged_ranges(spans):
    by_hash = defaultdict(list)
    for h, begin, end in spans:
        by_hash[h].append((begin, end))
    merged = {}
    for h, ranges in by_hash.items():
        out = []
        for a,b in sorted(ranges):
            if out and a <= out[-1][1]:
                out[-1] = (out[-1][0], max(out[-1][1], b))
            else:
                out.append((a,b))
        merged[h] = out
    return merged


def overlap(spans, other):
    ref = merged_ranges(other)
    total = sum(b-a for _,a,b in spans)
    repeated = sum(max(0.0, min(b,y)-max(a,x)) for h,a,b in spans for x,y in ref.get(h,[]))
    return repeated/total if total else 0.0


def finding(findings, code, scope, message, *, level='hold', exceptionable=False):
    findings.append({'finding_id':f'{code}:{scope}', 'code':code, 'level':level,
                     'message':message, 'exceptionable':exceptionable})


def validate_graphics(c, unit, total, desc, findings):
    gs = c.get('graphics')
    if not isinstance(gs, list):
        finding(findings,'graphics_schema',unit,'Missing content-specific graphic list.')
        return []
    good = []
    prev_end=0.0
    for j,g in enumerate(gs):
        k = f'{unit}:{j}'
        if not isinstance(g,dict):
            finding(findings,'graphics_schema',k,'Graphic must be an object.'); continue
        a,b = g.get('start'),g.get('end')
        kind, heading, lines, src = g.get('kind'),g.get('heading'),g.get('lines'),g.get('source_ref')
        base = num(a) and num(b) and 0 <= a < b <= total+0.01 and a>=prev_end-.001 and 1.5<=b-a<=15 and isinstance(kind,str) and kind in KINDS and text_ok(heading,44) and isinstance(lines,list) and 1<=len(lines)<=3 and all(text_ok(x,42) for x in lines) and url_ok(src) and src in desc
        if not base:
            finding(findings,'graphics_schema',k,'Require nonoverlapping valid time (1.5–15s), type, topic heading, 1–3 short labels and HTTPS source reference included in description.'); continue
        if kind == 'comparison':
            vals = g.get('values')
            if not (len(lines)==2 and isinstance(vals,list) and len(vals)==2 and all(num(x) and x >=0 for x in vals) and max(vals)>0 and text_ok(g.get('unit'),15)):
                finding(findings,'graphics_comparison',k,'Comparison requires two labels, two finite nonnegative quantities and a unit.'); continue
        if kind == 'mechanism' and len(lines) not in (2,3):
            finding(findings,'graphics_mechanism',k,'Mechanism needs 2–3 short process labels.'); continue
        if kind == 'callout' or 'point' in g:
            pt = g['point']
            if not (kind == 'callout' and isinstance(pt,list) and len(pt)==2 and all(num(x) for x in pt) and .03<=pt[0]<=.97 and .26<=pt[1]<=.68):
                finding(findings,'graphics_callout',k,'Callout needs normalized [x,y] in the safe picture area.'); continue
        if norm(heading) in ('caption','subtitles','credit','source','like and subscribe','subscribe') or not norm(heading) or not all(norm(x) for x in lines):
            finding(findings,'graphics_meaning',k,'Caption, credit or promotion is not original explanatory graphic evidence.'); continue
        good.append(g)
        prev_end=b
    return good


def changes_at(graphics, position, tolerance=.35):
    return any(abs(g['start']-position)<=tolerance or abs(g['end']-position)<=tolerance for g in graphics)


def inside_change(graphics, begin, end):
    return any(begin+0.5 < t < end-0.5 for g in graphics for t in (g['start'],g['end']))


def composition_changed(left,right):
    # Renderer supports wide/crop and horizontal framing x; a nominal field is not a cut.
    if left.get('mode') in ('wide','crop') and right.get('mode') in ('wide','crop') and left.get('mode') != right.get('mode'):
        return True
    if left.get('mode')==right.get('mode')=='crop':
        a,b=left.get('x',.5),right.get('x',.5)
        return num(a) and num(b) and abs(a-b)>=.12
    return False


def audit_unit(c, unit, desc, cap, findings, panels=True):
    sources,shots=c.get('sources'),c.get('shots')
    if not isinstance(sources,list) or not sources or not isinstance(shots,list) or not shots:
        finding(findings,'source_shots',unit,'No usable source or shot list.')
        return [],0.0,0,0.0,[]
    for j,s in enumerate(sources):
        if not isinstance(s,dict) or not url_ok(s.get('url')) or not url_ok(s.get('page')) or not isinstance(s.get('sha256'),str) or not SHA.fullmatch(s['sha256']) or not text_ok(s.get('rights_evidence')) or not text_ok(s.get('credit'),300) or s['page'] not in desc or s['credit'] not in desc:
            finding(findings,'source_trace',f'{unit}:{j}','Source must have official HTTPS asset/page, SHA-256, rights evidence, credit and public description linkage.')
    good_shots=[]
    pos=0.0
    for j,s in enumerate(shots):
        if not isinstance(s,dict) or type(s.get('source')) is not int or not 0<=s['source']<len(sources) or not isinstance(sources[s['source']],dict) or not num(s.get('start')) or not num(s.get('duration')) or s['start']<0 or s['duration']<=0:
            finding(findings,'shot_schema',f'{unit}:{j}','Invalid shot source or timing.'); continue
        good_shots.append((j,s,pos,sources[s['source']].get('sha256'))); pos+=s['duration']
    # Panels are drawn in documentaries only, so Shorts are not judged on them.
    graphics=validate_graphics(c,unit,pos,desc,findings) if panels else []
    longest=0.0
    group_dur=0.0; group_first=0; last=None
    for j,s,begin,h in good_shots:
        dur=float(s['duration']); longest=max(longest,dur)
        if dur>cap+.01:
            extension=inside_change(graphics,begin,begin+dur)
            finding(findings,'shot_duration',f'{unit}:{j}',f'{dur:.2f}s > {cap}s internal pacing target; longer takes need meaningful graphic change and a specific justification.',exceptionable=extension)
        if last:
            pj,prev,pbegin,ph=last
            contiguous=bool(h) and h==ph and abs(s['start']-(prev['start']+prev['duration']))<=.25
            distinct=composition_changed(prev,s) or changes_at(graphics,begin)
            if contiguous and not distinct:
                group_dur+=dur
            else:
                if group_dur>cap+.01 and pj>group_first:
                    finding(findings,'faux_cut',f'{unit}:{group_first}-{pj}',f'{group_dur:.2f}s contiguous same-source footage split without meaningful framing or graphic change.')
                group_first=j;group_dur=dur
        else:
            group_first=j;group_dur=dur
        last=(j,s,begin,h)
        longest=max(longest,group_dur)
    if last and group_dur>cap+.01 and last[0]>group_first:
        finding(findings,'faux_cut',f'{unit}:{group_first}-{last[0]}',f'{group_dur:.2f}s contiguous same-source footage split without meaningful framing or graphic change.')
    return graphics,pos,len(good_shots),longest,good_shots


def inventory(root, current_id, findings):
    paths=[]
    for rel in ('episodes/daily/queue','episodes/documentaries/queue'):
        paths.extend((root/rel).glob('*.json'))
    # Queue filenames are episode IDs. Include future queued approved files too.
    paths=sorted(paths,key=lambda p:p.stem,reverse=True)
    results=[]
    for p in paths:
        if p.stem==current_id:
            continue
        try:
            m=load_episode(p,root)
            review=m.get('review')
            if not isinstance(review,dict) or review.get('verdict')!='APPROVED':
                continue
            if m.get('id')!=p.stem:
                raise ValueError('Queue filename/id mismatch')
            if review.get('manifest_sha256') != manifest_digest(m):
                raise ValueError('Approved inventory manifest digest mismatch')
            results.append(extract(m,load_units(root,m)))
        except (ValueError,TypeError,KeyError,OSError) as exc:
            finding(findings,'inventory_unreadable',p.stem,f'Cannot reliably inspect approved/queued file {p.stem}: {exc}')
        if len(results)>=MAX_HISTORY:
            break
    return results


def audit_inventory(cur, history, findings):
    fmt=cur['format'];script=norm(cur['script']);title=norm(cur['title']);hook=hook_script(script)
    similarities=[]
    maxim=0.;aggregate=overlap(cur['spans'],[x for h in history for x in h['spans']])
    for old in history:
        oid=old['id'];same=old['format']==fmt
        ot=norm(old['title']);os=norm(old['script']);oh=hook_script(os)
        title_sim=jac(ngrams(title,2),ngrams(ot,2));script_sim=jac(ngrams(script),ngrams(os));hook_sim=jac(ngrams(hook,2),ngrams(oh,2))
        reuse=overlap(cur['spans'],old['spans']);maxim=max(maxim,reuse)
        if title and title==ot:
            finding(findings,'duplicate_title',oid,'Normalized title duplicates an approved queued episode.')
        elif title_sim>=.65:
            finding(findings,'title_similarity',oid,f'Title phrase overlap {title_sim:.0%}; verify distinct promise.',level='warn')
        if script and (script==os or script_sim>=.65):
            finding(findings,'duplicate_script',oid,f'Substantive script overlap {script_sim:.0%} with approved episode.')
        elif script_sim>=.20:
            finding(findings,'script_similarity',oid,f'Script phrase overlap {script_sim:.0%}; check original analysis.',level='warn')
        if hook and hook==oh or hook_sim>=.60:
            finding(findings,'hook_similarity',oid,f'Opening wording is similar ({hook_sim:.0%} bigram overlap).',level='warn')
        if reuse>=.80:
            finding(findings,'source_overlap',oid,f'{reuse:.0%} of current footage time overlaps exact prior source SHA/time ranges ({"same" if same else "cross"}-format). A substantive new perspective must be documented.',exceptionable=True)
        elif reuse>=.35:
            finding(findings,'source_reuse_warning',oid,f'{reuse:.0%} of current footage time overlaps exact prior source SHA/time ranges; assess genuine expansion.',level='warn')
        if any((title_sim>=.20,script_sim>=.10,hook_sim>=.20,reuse>=.10)):
            similarities.append({'episode_id':oid,'title_bigram':round(title_sim,3),'script_trigram':round(script_sim,3),'hook_bigram':round(hook_sim,3),'footage_overlap':round(reuse,3)})
    if aggregate>=.80 and maxim<.80:
        finding(findings,'aggregate_source_overlap','channel',f'{aggregate:.0%} of footage time overlaps multiple previous episodes combined.',exceptionable=True)
    same=[h for h in history if h['format']==fmt][:14]
    for key in ('topic','hook_style','structure','visual_style','narrator_id','delivery'):
        val=norm(cur['editorial'].get(key,'')); prior=[norm(h['editorial'].get(key,'')) for h in same if text_ok(h['editorial'].get(key,''))]
        if val and len(prior)>=3 and sum(p==val for p in prior[:5])>=3:
            finding(findings,'variation',key,f'{key} repeats in at least three recent declared {fmt} episodes. Consistency may be intentional, but review substance and presentation.',level='warn')
    pat=hook_pattern(script)
    if pat!='other' and sum(hook_pattern(h['script'])==pat for h in same[:5])>=2:
        finding(findings,'hook_pattern',pat,'Opening uses the same recognizable rhetorical pattern as two recent episodes.',level='warn')
    return {'prior_episodes':len(history),'prior_same_format_recent':len(same),'max_prior_footage_overlap':round(maxim,3),
            'aggregate_prior_footage_overlap':round(aggregate,3),'similarities':similarities}


def preview_sha(review):
    hashes=[]
    for obj in (review,review.get('audio_evidence'),review.get('visual_evidence')):
        if isinstance(obj,dict) and 'preview_sha256' in obj:
            h=obj['preview_sha256']
            if not isinstance(h,str) or not SHA.fullmatch(h):
                return None
            hashes.append(h)
    if not hashes or len(set(hashes))!=1:
        return None
    return hashes[0]


def approve(m, root, findings):
    episode_id=m['id'];review=m.get('review',{})
    p=root/f'episodes/compliance/approvals/{episode_id}.json'
    try:
        a=read_json(p)
    except (ValueError,TypeError,OSError) as exc:
        finding(findings,'approval_missing',episode_id,f'Compliance sidecar missing/unreadable: {exc}')
        return []
    identity=a.get('reviewer');other=review.get('reviewer') if isinstance(review,dict) else None
    if not text_ok(identity,100) or not text_ok(other,100) or not text_ok(m.get('producer'),100) or identity.strip().casefold() in {str(other).strip().casefold(),str(m.get('producer')).strip().casefold()} or str(other).strip().casefold()==str(m.get('producer')).strip().casefold():
        finding(findings,'approval_identity',episode_id,'Compliance, quality and producer identities must be distinct and nonempty.')
    if a.get('verdict')!='APPROVED' or a.get('issues')!=[]:
        finding(findings,'approval_verdict',episode_id,'Compliance approval must explicitly be APPROVED with empty issues.')
    digest=manifest_digest(m)
    if a.get('manifest_sha256')!=digest:
        finding(findings,'approval_manifest',episode_id,'Compliance manifest SHA is stale or absent.')
    if not isinstance(review,dict) or review.get('verdict')!='APPROVED' or review.get('manifest_sha256')!=digest:
        finding(findings,'approval_quality',episode_id,'Independent quality approval of this exact manifest missing.')
    expected=preview_sha(review) if isinstance(review,dict) else None
    if expected is None or a.get('preview_sha256')!=expected:
        finding(findings,'approval_preview',episode_id,'Compliance SHA must match actual preview SHA in the quality review; all evidence hashes must agree.')
    run_id=review.get('preview_run_id') if isinstance(review,dict) else None
    if type(run_id) is not int or run_id<=0 or ('preview_run_id' in a and a.get('preview_run_id')!=run_id):
        finding(findings,'approval_run',episode_id,'Quality review must record the positive preview Actions run ID; sidecar ID must agree if included.')
    checks=a.get('checks');e=a.get('evidence')
    if not isinstance(checks,dict) or set(checks)!=set(CHECKS) or any(checks[x] is not True for x in CHECKS):
        finding(findings,'approval_checks',episode_id,'All required compliance attestations must explicitly be true.')
    if not isinstance(e,dict) or any(not text_ok(e.get(x),4000) or len(e[x].strip())<20 for x in CHECKS):
        finding(findings,'approval_evidence',episode_id,'Document distinct evidence for each compliance check, not a bare pass flag.')
    # Never resolve holds using invalid attestation.
    if any(f['code'].startswith('approval_') for f in findings):
        return []
    exceptions=a.get('exceptions',[])
    if not isinstance(exceptions,list):
        finding(findings,'approval_exception',episode_id,'Exception list must be an array.'); return []
    eligible={f['finding_id']:f for f in findings if f['exceptionable'] and f['level']=='hold'}
    resolved=[]
    for x in exceptions:
        if not isinstance(x,dict) or not text_ok(x.get('reason'),1500) or len(x['reason'].strip())<20 or not isinstance(x.get('finding_id'),str) or x['finding_id'] not in eligible or x['finding_id'] in resolved:
            finding(findings,'approval_exception',episode_id,'Exceptions need a unique currently eligible finding_id and a specific reason.'); continue
        resolved.append(x['finding_id'])
    return resolved


def audit(path, root=ROOT, require_approval=False, strict=None):
    m=load_episode(path,root);episode_id,d=iso_id(m);applies=d>=POLICY_START
    fmt='documentary' if 'chapters' in m else 'short'; cap=8 if fmt=='documentary' else 5
    if strict is None: strict=fmt=='documentary'
    findings=[];units=load_units(root,m); desc=str(m.get('description',''))
    cur=extract(m,units);ed=m.get('editorial',{})
    if not isinstance(ed,dict): ed={}
    for k in META:
        if not text_ok(ed.get(k),2000 if k=='thesis' else 150):
            finding(findings,'editorial_metadata',k,f'Missing substantive editorial {k}.')
    claims=ed.get('claims',[])
    if not isinstance(claims,list) or not claims:
        finding(findings,'claim_trace','episode','Provide traceable factual claim records.')
    else:
        for j,c in enumerate(claims):
            refs=c.get('source_refs') if isinstance(c,dict) else None
            if not isinstance(c,dict) or not text_ok(c.get('claim'),1000) or not isinstance(refs,list) or not refs or any(not url_ok(u) or u not in desc for u in refs):
                finding(findings,'claim_trace',str(j),'Each factual claim needs evidence source_refs HTTPS URL(s) in public description.')
    if isinstance(claims,list):
        refs={u for c in claims if isinstance(c,dict) and isinstance(c.get('source_refs'),list) for u in c['source_refs'] if isinstance(u,str) and url_ok(u)}
        if len(refs)==1:
            finding(findings,'research_breadth','episode','Claims cite only one distinct source URL; ensure the commentary adds genuine knowledge rather than paraphrasing it.',level='warn')
    graphics=[];duration=0.;shot_count=0;longest=0.;timeline=[];global_graphics=[]
    for name,c in units:
        g,t,n,long,shots=audit_unit(c,name,desc,cap,findings,strict)
        timeline.extend((name,j,s,duration+pos,h) for j,s,pos,h in shots)
        global_graphics.extend({**x,'start':x['start']+duration,'end':x['end']+duration} for x in g)
        graphics.extend(g);duration+=t;shot_count+=n;longest=max(longest,long)
    # Detect one uninterrupted source run hidden across documentary chapter boundaries.
    group=[];group_duration=0.
    for item in timeline:
        name,j,s,begin,h=item
        if group:
            pn,pj,prev,pbegin,ph=group[-1]
            cont=bool(h) and h==ph and abs(s['start']-(prev['start']+prev['duration']))<=.25 and not composition_changed(prev,s) and not changes_at(global_graphics,begin)
            if not cont:
                if len({x[0] for x in group})>1 and group_duration>cap+.01:
                    finding(findings,'cross_chapter_faux_cut',f'{group[0][0]}:{group[0][1]}-{pn}:{pj}',f'{group_duration:.2f}s continuous source run spans chapter cuts without meaningful change.')
                longest=max(longest,group_duration);group=[];group_duration=0.
        group.append(item);group_duration+=s['duration']
    if group and len({x[0] for x in group})>1 and group_duration>cap+.01:
        finding(findings,'cross_chapter_faux_cut',f'{group[0][0]}:{group[0][1]}-{group[-1][0]}:{group[-1][1]}',f'{group_duration:.2f}s continuous source run spans chapter cuts without meaningful change.')
    longest=max(longest,group_duration)
    unique={ (g['kind'],tuple(norm(x) for x in g['lines']),tuple(g.get('values',[])) if g['kind']=='comparison' else (),norm(g.get('unit',''))) for g in graphics }
    types=sorted({g['kind'] for g in graphics});required=6 if fmt=='documentary' else 2
    if strict and (len(unique)<required or len(types)<2):
        finding(findings,'graphics_minimum','episode',f'Need {required} distinct explanatory graphics across at least two types; have {len(unique)} and {len(types)} types.')
    spans=cur['spans'];by=merged_ranges(spans);source_seconds=Counter()
    for h,a,b in spans:source_seconds[h]+=b-a
    total=sum(source_seconds.values());union=sum(b-a for ranges in by.values() for a,b in ranges);internal_reuse=(total-union)/total if total else 0.0
    if internal_reuse>=.5:
        finding(findings,'internal_source_overlap','episode',f'{internal_reuse:.0%} of footage time repeats within this episode.',exceptionable=True)
    elif internal_reuse>=.15:
        finding(findings,'internal_source_reuse_warning','episode',f'{internal_reuse:.0%} of footage time repeats within this episode.',level='warn')
    if total and max(source_seconds.values())/total>=.8:
        finding(findings,'source_concentration','episode','At least 80% of footage time uses one source asset; verify analytical transformation rather than merely narrating it.',level='warn')
    hist=inventory(root,episode_id,findings);stats=audit_inventory(cur,hist,findings)
    metrics={'duration':round(duration,3),'shots':shot_count,'longest_untransformed_run':round(longest,3),'source_assets':len(by),
             'distinct_graphics':len(unique),'graphic_types':types,'graphic_seconds':round(sum(g['end']-g['start'] for g in graphics),3),
             'internal_footage_overlap':round(internal_reuse,3),**stats}
    if not strict:
        for f in findings:
            if f['code'] in STYLE:f['level']='warn'
    fast=isinstance(m.get('review'),dict) and m['review'].get('mode')=='fast'
    if fast and require_approval:
        try:validate_fast(m['review'],m)
        except ValueError as err:finding(findings,'approval_fast',episode_id,str(err))
    resolved=approve(m,root,findings) if require_approval and applies and not fast else []
    holds=[f for f in findings if f['level']=='hold' and f['finding_id'] not in resolved]
    status='legacy_advisory' if not applies else ('HOLD' if holds else ('APPROVED_GATE' if require_approval else 'PREFLIGHT_OK'))
    return {'episode_id':episode_id,'format':fmt,'policy_start':str(POLICY_START),'policy_applies':applies,'status':status,
            'manifest_sha256':manifest_digest(m),'metrics':metrics,'findings':findings,'resolved_by_exception':resolved,'unresolved_hold_count':len(holds),
            'disclaimer':'Internal editorial safeguards only; metrics do not establish legal compliance or monetization eligibility.'}


def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--manifest',type=Path,required=True);a.add_argument('--root',type=Path,default=ROOT);a.add_argument('--require-approval',action='store_true');a.add_argument('--out',type=Path);args=a.parse_args()
    try:
        result=audit(args.manifest,args.root.resolve(),args.require_approval)
    except (OSError,ValueError,TypeError,KeyError) as err:
        result={'status':'HOLD','error':str(err)}
    rendered=json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(rendered,encoding='utf-8')
    else:
        print(rendered,end='')
    return 1 if args.require_approval and result['status']=='HOLD' else 0

if __name__=='__main__':
    raise SystemExit(main())
