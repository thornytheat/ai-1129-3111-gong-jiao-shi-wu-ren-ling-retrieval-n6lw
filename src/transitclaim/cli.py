from argparse import ArgumentParser
from enum import Enum
from pathlib import Path
import json
import sys

from .flow import replay,run_search,sample_case
from .settings import TITLE,case_records,read_json,source_records
from .claim_intake.contracts import RequestError
from .index_serving.contracts import ServingBusy
from .index_serving.service import run_served_search

Phase=Enum('Phase',{token:token for token in ('request','snapshot','recall','eligibility','ranking','audit')},type=str)


def cli_parser():
    common=ArgumentParser(add_help=False)
    common.add_argument('--ledger',type=Path)
    phases=ArgumentParser(add_help=False)
    phases.add_argument('--stage',choices=[member.value for member in Phase],default='audit')
    root=ArgumentParser(prog='transitclaim',description=TITLE)
    routes=root.add_subparsers(dest='mode',required=True)
    routes.add_parser('cases')
    sample=routes.add_parser('search',parents=[common,phases]); sample.add_argument('case',nargs='?',default='primary')
    request=routes.add_parser('inspect',parents=[common,phases]); request.add_argument('request',type=Path)
    metric=routes.add_parser('evaluate',parents=[common]); metric.add_argument('--cutoff',type=int,default=5)
    served=routes.add_parser('serve',parents=[common]); served.add_argument('case',nargs='?',default='primary')
    served.add_argument('--delta',type=Path); served.add_argument('--withdraw',action='append',default=[])
    served.add_argument('--deadline',type=float,default=100.0); served.add_argument('--settled',action='store_true')
    return root


def compile_report(options):
    match options.mode:
        case 'cases':
            return [{field:case[field] for field in ('request','key','label')} for case in case_records()]
        case 'evaluate':
            dataset=source_records(options.ledger)
            return replay(case_records(),dataset,options.cutoff)
        case 'serve':
            supplements=read_json(options.delta) if options.delta else ()
            return run_served_search(sample_case(options.case)['request'],ledger=source_records(options.ledger),
                                     supplements=supplements,withdrawals=options.withdraw,
                                     deadline_ms=options.deadline,settle_rebuild=options.settled).receipt()
        case 'inspect':
            lookup=read_json(options.request)
        case 'search':
            lookup=sample_case(options.case)['request']
    stage=Phase(options.stage)
    business=run_search(lookup,source_records(options.ledger))
    return business.stage(stage.value)


def main(argv=None):
    options=cli_parser().parse_args(argv)
    output=sys.stdout
    try:
        data=compile_report(options)
    except RequestError as rejected:
        data={'fields':rejected.errors,'code':'REQUEST_INVALID'}
        output=sys.stderr
    except ServingBusy as rejected:
        data={**rejected.receipt,'code':'SERVING_INCOMPLETE'}
        output=sys.stderr
    except (ValueError,KeyError,OSError) as rejected:
        data={'reason':str(rejected),'code':'OPERATION_FAILED'}
        output=sys.stderr
    output.write(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    return 2 if output is sys.stderr else 0


if __name__=='__main__':
    sys.exit(main())
