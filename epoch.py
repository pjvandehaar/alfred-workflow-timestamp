#!/usr/bin/env python3
# encoding: utf-8

"""
This Alfred workflow lets you convert Unix Epoch Timestamps <-> Human-Readable Dates/Times.

It pulls from:
- Alfred arguments
- Clipboard
- Current time

It supports:
- Seconds
- Milliseconds
- Microseconds
- Datetime string
"""

## TODO: Have a consistent output format: "1969-01-01 12:00:12 = 12345 ms" with subtitle="[ARG]"


import datetime, re, subprocess, sys
from importlib import reload

from workflow import Workflow, ICON_CLOCK, ICON_NOTE

reload(sys)  # What does this do?

LOGGER = None  # Set in the main...
MAX_SECONDS_TIMESTAMP = 10000000000
MAX_SUBSECONDS_ITERATION = 4




def main(_workflow_) -> None:
    """Processes command line arguments, clipboard content, and adds current timestamp to the workflow."""
    ## arg:
    if len(_workflow_.args) and _workflow_.args[0]:
        query = str(_workflow_.args[0])
        LOGGER.debug(f'Got query [{query}]')
        attempt_conversions(_workflow_, query, prefix='[ARG] ')

    ## clipboard:
    clipboard = get_clipboard_data()
    if clipboard:
        LOGGER.debug(f'Got clipboard [{clipboard}]')
        attempt_conversions(_workflow_, clipboard, prefix='[CLIPBOARD] ')

    ## now:
    add_current(_workflow_, 'sec', 1)

    _workflow_.send_feedback()  # writes out the results as suggestions



def attempt_conversions(workflow, input:str, prefix:str='') -> None:
    """Attempts to convert input string to either timestamp or datetime format."""
    ## Try as timestamp:
    if input.isdigit():
        try:
            timestamp = int(input)
            add_epoch_to_time_conversion(workflow, timestamp, f'{prefix}', datetime.datetime.utcfromtimestamp)
        except:
            LOGGER.error(f'Failed reading [{input}] as an epoch timestamp')

    ## Try as "2024-10-07 10:12:34"
    match = re.fullmatch(r'^(\d{4}-\d{2}-\d{2})?[ T]?((\d{2}:\d{2})(:\d{2})?(\.\d+)?)?$', input)
    if match and (match.group(1) or match.group(2)):
        date, time, hour_minutes, seconds, subseconds = match.groups()
        if date or time:
            dt = datetime.datetime.strptime(
                (date or datetime.datetime.now().strftime('%Y-%m-%d')) + ' ' +
                (hour_minutes or '00:00') + (seconds or ':00') +
                ('.000000' if subseconds is None else subseconds[:7]),
                '%Y-%m-%d %H:%M:%S.%f'
            )

            add_time_to_epoch_conversion(workflow, dt, f'{prefix} sec', datetime.datetime.utcfromtimestamp, 1)

def add_epoch_to_time_conversion(workflow, timestamp:int, descriptor:str, converter) -> None:
    """Converts epoch timestamp to human-readable datetime and adds it to workflow results."""
    converted: str = convert(timestamp, converter)
    description = descriptor + ' time for ' + str(timestamp)
    if converted is None:
        raise Exception(f'Timestamp [{timestamp}] is not supported')
    else:
        LOGGER.debug(f'Returning [{converted}] as [{description}] for [{timestamp}]')
        workflow.add_item(title=converted, subtitle=description, arg=converted, valid=True, icon=ICON_CLOCK)

def add_time_to_epoch_conversion(workflow, dt, descriptor, converter, multiplier, tzinfo=None) -> None:
    """Converts datetime to epoch timestamp and adds it to workflow results."""
    epoch_dt = converter(0, tzinfo) if tzinfo is not None else converter(0)
    converted = str(int((dt.replace(tzinfo=tzinfo) - epoch_dt).total_seconds() * multiplier))
    description = descriptor + ' for ' + str(dt)
    workflow.add_item(title=converted, subtitle=description, arg=converted, valid=True, icon=ICON_CLOCK)



def add_current(workflow, unit:str, multiplier:float) -> None:
    """Adds current timestamp to workflow results."""
    now_timestamp = datetime.datetime.timestamp(datetime.datetime.now())
    now_timestamp_str = str(int(now_timestamp * multiplier))
    workflow.add_item(title=now_timestamp_str, subtitle=f'[NOW] {unit}', arg=now_timestamp_str, valid=True, icon=ICON_NOTE)


## utilities:

def get_clipboard_data() -> str:
    """Returns the current clipboard content."""
    return str(subprocess.check_output(['pbpaste']).decode())

def get_divisor(timestamp:int) -> int:
    """Determines appropriate divisor for timestamp based on its magnitude."""
    for power in range(MAX_SUBSECONDS_ITERATION):
        divisor = pow(1e3, power)
        if timestamp < MAX_SECONDS_TIMESTAMP * divisor:
            return int(divisor)
    return 0

def convert(timestamp:int, converter) -> str:
    """Converts timestamp to human-readable datetime string with subsecond precision."""
    divisor = get_divisor(timestamp)
    LOGGER.debug(f'Found divisor [{divisor}] for timestamp [{timestamp}]')
    if divisor > 0:
        seconds, subseconds = divmod(timestamp, divisor)
        subseconds_str = '{:.9f}'.format(subseconds / float(divisor))
        return converter(seconds).isoformat() + subseconds_str[1:].rstrip('0').rstrip('.')



if __name__ == u"__main__":
    wf = Workflow()
    LOGGER = wf.logger
    sys.exit(wf.run(main))
