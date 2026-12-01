"""AdaptiTutor — local, grounded and adaptive course tutor."""
import json, os, sys
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); load_dotenv(ROOT / '.env')
os.environ.setdefault('TOKENIZERS_PARALLELISM', 'false')

from config.settings import LOW_MASTERY, HIGH_MASTERY, TOP_K
from core.agent import decide
from core.embeddings import embed_texts, get_backend
from core.generator import stream_answer, finalize_answer
from core.guardrails import academic_disclaimer
from core.ingest import ingest_bytes
from core.llm_service import LLMService, LLMError
from core.mastery import MasteryTracker
from core.material_diagnostics import diagnose
from core.personalize import directives, effective_level
from core.quiz_generator import generate_quiz
from core.retriever import Retriever
from core.student_profile import load_profile, save_profile
from core.topics import assign_topics
from core.vector_store import ChromaVectorStore
from evaluation.run_all import run_all

st.set_page_config(page_title='AdaptiTutor', page_icon='🎓', layout='wide', initial_sidebar_state='expanded')
st.markdown('''<style>
.block-container{max-width:1180px;padding-top:2rem;padding-bottom:3rem}.stApp{background:#fbfcfe}
[data-testid="stSidebar"]{background:#111827}[data-testid="stSidebar"] *{color:#e5e7eb!important}
h1,h2,h3{letter-spacing:-.025em}.hero{padding:28px 30px;border:1px solid #e5e7eb;border-radius:20px;background:white;box-shadow:0 8px 30px rgba(15,23,42,.05);margin-bottom:20px}
.eyebrow{font-size:.78rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:#4f46e5}.muted{color:#64748b}.pill{display:inline-block;padding:5px 10px;border-radius:999px;background:#eef2ff;color:#3730a3;font-size:.8rem;font-weight:650;margin-right:6px}
.card{padding:18px;border:1px solid #e5e7eb;border-radius:16px;background:white;margin:8px 0}.good{color:#047857}.warn{color:#b45309}
div[data-testid="stMetric"]{background:white;border:1px solid #e5e7eb;padding:12px 16px;border-radius:14px}
.stButton>button{border-radius:10px;font-weight:650}.stButton>button[kind="primary"]{box-shadow:none}
</style>''', unsafe_allow_html=True)

DEFAULTS = {'kb':None,'retriever':None,'topics':[],'ing':None,'quiz':None,'quiz_result':None,'quiz_hits':[],
            'quiz_id':0,'last_hits':[],'bench':None,'profile':load_profile('demo','Student','beginner')}
for k,v in DEFAULTS.items(): st.session_state.setdefault(k,v)
llm, tracker = LLMService(), MasteryTracker()

PAGES=['🏠 Home','📚 Course Material','🎓 Learn','📝 Quiz','📈 My Progress','🤖 Tutor Decisions','📊 Benchmarks','🧠 System Architecture']
page=st.sidebar.radio('AdaptiTutor',PAGES)
st.sidebar.markdown('---'); st.sidebar.caption(llm.status)
if st.session_state.kb: st.sidebar.caption(f'Knowledge base ready · {len(st.session_state.topics)} topics')
st.sidebar.caption('Private local generation via Ollama')
with st.sidebar.expander('Academic use'): st.write(academic_disclaimer())


def hero(kicker,title,body):
    st.markdown(f'<div class="hero"><div class="eyebrow">{kicker}</div><h1>{title}</h1><div class="muted">{body}</div></div>',unsafe_allow_html=True)


def build(data,name):
    with st.spinner('Reading, chunking and indexing your material…'):
        ing=ingest_bytes(data,name); topics=assign_topics(ing['chunks']); em=embed_texts([c.text for c in ing['chunks']])
        store=ChromaVectorStore(ROOT/'.chroma',f'doc_{ing["hash"]}'); store.add(ing['chunks'],em)
        st.session_state.update(kb=store,retriever=Retriever(store,embed_texts),topics=topics,ing=ing,quiz=None,quiz_result=None,quiz_hits=[],bench=None)
    return ing


def source_cards(hits, ids=None):
    chosen=[h for h in hits if not ids or h.chunk_id in ids]
    for h in chosen:
        with st.expander(f'{h.chunk_id} · {h.source} · pages {h.page_start}-{h.page_end} · relevance {h.score:.2f}'):
            st.caption(h.topic); st.write(h.text)

if page=='🏠 Home':
    hero('LOCAL • GROUNDED • ADAPTIVE','Learn from your own course material','A private study companion that retrieves evidence from your PDF, explains it at your level, quizzes you, and adapts from your answers.')
    a,b,c=st.columns(3)
    a.metric('LLM','Ollama local'); b.metric('Knowledge base','Ready' if st.session_state.kb else 'Not built'); c.metric('Learning loop','RAG → Quiz → Mastery')
    st.subheader('How a study session works')
    st.markdown('**01 · Add material**  Upload a PDF/TXT/MD and build the knowledge base.  \n**02 · Learn**  Ask a question; answers must cite retrieved chunks.  \n**03 · Practice**  Take PDF-grounded quizzes. Your mastery and teaching strategy update after every answer.')

elif page=='📚 Course Material':
    hero('KNOWLEDGE BASE','Course material','Everything downstream—answers, quizzes and diagnostics—uses the material indexed here.')
    choice=st.radio('Source',['Upload PDF/TXT/MD','Bundled sample notes'],horizontal=True); data=name=None
    if choice=='Bundled sample notes': name='sample_notes.txt'; data=(ROOT/'data/sample_notes.txt').read_bytes()
    else:
        f=st.file_uploader('Drop your course file here',type=['pdf','txt','md'])
        if f: data,name=f.getvalue(),f.name
    if data and st.button('Build knowledge base',type='primary'):
        try:
            ing=build(data,name); st.success(f'Indexed {len(ing["chunks"])} chunks across {len(ing["pages"])} page(s).')
            if ing.get('warning'): st.warning(ing['warning'])
        except Exception as e: st.error(f'Could not build knowledge base: {e}')
    if st.session_state.ing:
        ing=st.session_state.ing; c1,c2,c3=st.columns(3); c1.metric('Pages',len(ing['pages'])); c2.metric('Chunks',len(ing['chunks'])); c3.metric('Topics',len(st.session_state.topics))
        st.markdown(' '.join(f'<span class="pill">{t}</span>' for t in st.session_state.topics[:12]),unsafe_allow_html=True)
        with st.expander('Inspect indexed chunks'):
            st.dataframe([{'id':c.chunk_id,'topic':c.topic,'pages':f'{c.page_start}-{c.page_end}','preview':c.text[:170]} for c in ing['chunks']],use_container_width=True,hide_index=True)

elif page=='🎓 Learn':
    hero('ASK YOUR MATERIAL','Learn','Fast local explanations, grounded in retrieved course evidence—not the model’s memory.')
    p=st.session_state.profile
    x,y=st.columns([1,1]); p['name']=x.text_input('Name / nickname',p.get('name','Student')); levels=['beginner','intermediate','advanced','auto']; current=p.get('baseline_level','beginner'); p['baseline_level']=y.selectbox('Starting level',levels,index=levels.index(current) if current in levels else 0)
    q=st.text_input('What do you want to understand?',placeholder='e.g. Explain ELBO in simple terms')
    if st.button('Ask AdaptiTutor',type='primary'):
        if not q.strip(): st.warning('Type a question first.')
        elif not st.session_state.retriever: st.error('Build the knowledge base first.')
        else:
            hits=st.session_state.retriever.retrieve(q,TOP_K); st.session_state.last_hits=hits
            if not hits: st.warning('I could not find enough evidence in the uploaded material for that question.')
            elif not llm.available: st.error('Ollama is unavailable. Start Ollama and confirm the configured model is installed.')
            else:
                topic=hits[0].topic; stats=p.get('topic_stats',{}).get(topic,{}); mastery=p.get('topic_mastery',{}).get(topic,.3); lvl=effective_level(p['baseline_level'],mastery,stats.get('attempts',0))
                try:
                    st.caption(f'Retrieved {len(hits)} supporting chunks · explaining at {lvl} level')
                    parts=[]
                    def live():
                        for piece in stream_answer(llm,q,hits,directives(lvl,p.get('preferred_style','analogy'))): parts.append(piece); yield piece
                    st.write_stream(live()); ans=finalize_answer(''.join(parts),hits)
                    st.caption(f'{"Grounded" if ans.sufficient_evidence else "Check grounding"} · retrieval confidence {ans.confidence:.2f} · topic: {topic}')
                    st.subheader('Sources used'); source_cards(hits,ans.cited_chunk_ids or None)
                except (LLMError,ValueError,RuntimeError) as e: st.error(str(e))
    save_profile(p)

elif page=='📝 Quiz':
    hero('ACTIVE RECALL','Adaptive quiz','Questions are generated from retrieved chunks in your uploaded material. Difficulty follows your mastery.')
    p=st.session_state.profile
    if not st.session_state.retriever: st.info('Build a knowledge base first.')
    else:
        topics=st.session_state.topics or ['General']; topic=st.selectbox('Practice topic',topics)
        mastery=p.get('topic_mastery',{}).get(topic,.3); difficulty='easy' if mastery<LOW_MASTERY else ('hard' if mastery>=HIGH_MASTERY else 'medium')
        c1,c2=st.columns(2); c1.metric('Current mastery',f'{mastery:.0%}'); c2.metric('Next difficulty',difficulty.title())
        if st.button('Generate PDF-grounded question',type='primary'):
            if not llm.available: st.error('Ollama is unavailable.')
            else:
                hits=st.session_state.retriever.retrieve(topic,TOP_K,topic_filter=topic) or st.session_state.retriever.retrieve(topic,TOP_K)
                if not hits: st.warning('No relevant chunks found for this topic.')
                else:
                    try:
                        with st.spinner('Creating a question from your material…'): quiz=generate_quiz(llm,topic,hits,difficulty)
                        st.session_state.quiz=quiz; st.session_state.quiz_hits=hits; st.session_state.quiz_result=None; st.session_state.quiz_id+=1
                    except Exception as e: st.error(str(e))
        quiz=st.session_state.quiz
        if quiz:
            st.markdown(f'<div class="card"><b>{quiz.difficulty.title()} · {quiz.topic}</b><h3>{quiz.question}</h3></div>',unsafe_allow_html=True)
            answered=st.session_state.quiz_result is not None
            pick=st.radio('Choose one',range(4),format_func=lambda i:quiz.options[i],key=f'quiz_pick_{st.session_state.quiz_id}',disabled=answered)
            if st.button('Submit answer',disabled=answered):
                correct=pick==quiz.correct_index; before=p.get('topic_mastery',{}).get(quiz.topic,.3); after=tracker.update(before,correct)
                p.setdefault('topic_mastery',{})[quiz.topic]=after; s=p.setdefault('topic_stats',{}).setdefault(quiz.topic,{'attempts':0,'correct':0,'reteach_count':0,'streak':0})
                s['attempts']+=1; s['correct']+=int(correct); s['streak']=s.get('streak',0)+1 if correct else 0
                d=decide(after,s['attempts'],correct,s['streak'],s.get('reteach_count',0)); s['reteach_count']+=int(d.action=='RE-TEACH')
                event={'topic':quiz.topic,'correct':correct,'mastery':round(after,3),'difficulty':quiz.difficulty,'question':quiz.question}
                p.setdefault('history',[]).append(event); p.setdefault('decisions',[]).append({'topic':quiz.topic,'mastery_before':round(before,3),'mastery_after':round(after,3),'action':d.action,'reason':d.reason})
                save_profile(p); st.session_state.quiz_result={'correct':correct,'before':before,'after':after,'decision':d}; st.rerun()
            result=st.session_state.quiz_result
            if result:
                if result['correct']: st.success('Correct — nice work.')
                else: st.error(f'Not quite. Correct answer: {quiz.options[quiz.correct_index]}')
                st.write(quiz.explanation); st.info(f'Next teaching action: **{result["decision"].action}** — {result["decision"].reason}')
                st.metric('Updated mastery',f'{result["after"]:.0%}',delta=f'{result["after"]-result["before"]:+.0%}')
                st.subheader('Evidence from your PDF'); source_cards(st.session_state.quiz_hits,quiz.source_chunk_ids)

elif page=='📈 My Progress':
    hero('YOUR LEARNING DATA','Progress','Mastery is updated only from quiz evidence. It is a learning estimate—not an exam grade.')
    p=st.session_state.profile; stats=p.get('topic_stats',{}); mastery=p.get('topic_mastery',{})
    attempts=sum(v.get('attempts',0) for v in stats.values()); correct=sum(v.get('correct',0) for v in stats.values()); avg=(sum(mastery.values())/len(mastery)) if mastery else 0
    a,b,c=st.columns(3); a.metric('Questions attempted',attempts); b.metric('Accuracy',f'{correct/attempts:.0%}' if attempts else '—'); c.metric('Average mastery',f'{avg:.0%}' if mastery else '—')
    if mastery: st.bar_chart(mastery)
    else: st.info('Take a quiz to start building mastery evidence.')
    if stats:
        rows=[{'topic':t,'mastery':f'{mastery.get(t,.3):.0%}','attempts':s.get('attempts',0),'correct':s.get('correct',0),'accuracy':f'{s.get("correct",0)/s.get("attempts",1):.0%}','streak':s.get('streak',0)} for t,s in stats.items()]
        st.dataframe(rows,use_container_width=True,hide_index=True)
    if p.get('history'):
        with st.expander('Recent quiz activity',expanded=True): st.dataframe(list(reversed(p['history'][-12:])),use_container_width=True,hide_index=True)
    st.download_button('Export learning profile',json.dumps(p,indent=2),'adaptitutor_profile.json','application/json')
    if st.button('Reset learning progress'):
        p.update({'topic_mastery':{},'topic_stats':{},'history':[],'decisions':[]}); save_profile(p); st.session_state.quiz=None; st.session_state.quiz_result=None; st.rerun()

elif page=='🤖 Tutor Decisions':
    hero('ADAPTIVE POLICY','Tutor decisions','The LLM writes explanations and questions. These deterministic rules—not the LLM—decide how teaching should change.')
    st.markdown('**ADVANCE** → mastery is high + correct streak · **RE-TEACH** → wrong answer while mastery is not high · **SIMPLIFY** → mastery remains low after repeated attempts · **CONTINUE** → gather more evidence at the current level.')
    decisions=st.session_state.profile.get('decisions',[])
    if not decisions: st.info('No decisions yet. Submit a quiz answer first.')
    else:
        last=decisions[-1]; st.markdown(f'<div class="card"><div class="eyebrow">Latest action</div><h2>{last["action"]}</h2><b>{last["topic"]}</b><p>{last["reason"]}</p><span class="pill">{last["mastery_before"]:.0%} → {last["mastery_after"]:.0%}</span></div>',unsafe_allow_html=True)
        st.dataframe(list(reversed(decisions)),use_container_width=True,hide_index=True)

elif page=='📊 Benchmarks':
    hero('SYSTEM HEALTH','Benchmarks & diagnostics','Separate checks for your current uploaded material from the project’s reproducible synthetic evaluation.')
    if st.session_state.ing:
        d=diagnose(st.session_state.ing,st.session_state.retriever,st.session_state.topics)
        st.subheader('Current material diagnostics'); a,b,c,dcol=st.columns(4); a.metric('Pages',d['pages']); b.metric('Chunks',d['chunks']); c.metric('Topics',d['topics']); dcol.metric('Retrieval coverage',f'{d["retrieval_coverage"]:.0%}')
        st.dataframe(d['retrieval_probes'],use_container_width=True,hide_index=True)
        with st.expander('Topic distribution'): st.json(d['topic_distribution'])
    else: st.info('Build a knowledge base to see diagnostics for your uploaded material.')
    st.divider(); st.subheader('Reproducible project evaluation'); st.caption('This section uses bundled sample data and simulated learners. It is not evidence about your uploaded PDF or real student learning.')
    if st.button('Run synthetic evaluation'):
        with st.spinner('Running deterministic evaluation…'): st.session_state.bench=run_all()
    if st.session_state.bench:
        st.json(st.session_state.bench); st.download_button('Download benchmark JSON',json.dumps(st.session_state.bench,indent=2),'benchmark_results.json','application/json')

elif page=='🧠 System Architecture':
    hero('UNDER THE HOOD','System architecture','A transparent RAG + adaptive-learning loop. Generation stays local through Ollama.')
    st.graphviz_chart('digraph { rankdir=LR; node [shape=box style="rounded"]; Material->Chunks->Embeddings->VectorStore->Retrieval->Personalization->Ollama; Ollama->Answer; Retrieval->Quiz; Quiz->Mastery->Policy->Personalization; }')
    st.markdown('**RAG:** MiniLM embeddings + vector retrieval ground answers and quizzes in course chunks.  \n**Generation:** local Ollama/Qwen writes explanations and structured quiz content.  \n**Validation:** citations and Pydantic schemas constrain generated output.  \n**Adaptation:** BKT-style mastery updates plus deterministic policy choose ADVANCE / RE-TEACH / SIMPLIFY / CONTINUE. The LLM never chooses the policy action.')
