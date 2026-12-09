"""Small validated plan for the supported research domain."""
import jsonschema
import uuid
from .goal_parser import parse_goal

STAGES=['search_metadata','filter_rank_select','open_verify_abstracts','show_exact_pdf_targets','await_per_paper_approval','download_verify_approved','export_collection_report']
SCHEMA={'type':'object','required':['workflow_type','topic','requested_count','source','date_constraint','date_range','sort_order','open_abstracts','download_pdfs','generate_report'],
 'properties':{'workflow_type':{'const':'research_collection'},'topic':{'type':'string','minLength':1,'maxLength':250},
 'requested_count':{'type':'integer','minimum':1,'maximum':20},'source':{'const':'arxiv'},
 'date_constraint':{'type':['object','null']},'date_range':{'type':'object','required':['start','end','anchored_today']},
 'sort_order':{'enum':['newest','relevance']},'open_abstracts':{'type':'boolean'},'download_pdfs':{'type':'boolean'},'generate_report':{'type':'boolean'}},'additionalProperties':False}


def make_research_plan(command,goal):
    jsonschema.validate(goal,SCHEMA)
    # Round-trip the original instruction; do not accept an arbitrary injected action plan.
    parsed=parse_goal(command,recent_months=(goal['date_constraint'] or {}).get('months',12),
                      today=__import__('datetime').date.fromisoformat(goal['date_range']['anchored_today']))
    if parsed.get('goal')!=goal:raise ValueError('Goal does not match the original instruction')
    return {'id':uuid.uuid4().hex,'workflow_type':'research_collection','command':command,'goal':goal,
            'planner':'deterministic bounded research workflow','stages':[
                {'name':n,'state':'pending'} for n in STAGES]}
