#!/usr/bin/env python3
# encoding: utf-8

"""
This Alfred workflow lets you convert Unix Epoch Timestamps <-> Human-Readable Dates/Times.

It pulls args from:
- Alfred arguments
- Clipboard
- Current time

It supports:
- Seconds since 1970
- Milliseconds since 1970
- Microseconds since 1970
- Nanoseconds since 1970
- Datetime string

Note: Epoch Timestamps are timezone-universal.
      ie, they're the number of seconds since 1970-01-01 00:00:00 UTC.
      ie, timestamp=0 is 1970-01-01 00:00:00 UTC.  That's 1969-12-31 19:00:00 in the USA.
      Q: Should we display the local datetime, or just the UTC datetime?
      I use timestamps for databases, which think in UTC.
      It would be nice to display both, though.
"""

## To test this, run `python3 epoch.py 1712534400 -1 1970-01-01T00:00:42 && echo`



import datetime, re, subprocess, sys
from importlib import reload
import time
from typing import Optional, List, Tuple

from workflow import Workflow, ICON_CLOCK

reload(sys)  # What does this do?
def assert_eq(*args) -> None:
    if len(args) < 2: raise Exception('assert_eq requires at least 2 arguments')
    if any(a != args[0] for a in args[1:]):
        raise Exception(f'Not all equal: {args}')


class TerminalLogger:
    """Simple terminal logger for when running in terminal"""
    def debug(self, message): print(f"DEBUG: {message}", file=sys.stderr)
    def error(self, message): print(f"ERROR: {message}", file=sys.stderr)
    def info(self, message): print(f"INFO: {message}", file=sys.stderr)
    def warning(self, message): print(f"WARNING: {message}", file=sys.stderr)
LOGGER = TerminalLogger()  # overridden in __main__



def main(workflow: Workflow) -> None:
    """Outputs Alfred results for command line arguments, clipboard content, and current time."""
    try:
        ## args:
        args: List[str] = workflow.args if len(workflow.args) >= 2 else workflow.args[0].split()
        for i, arg in enumerate(args):
            if arg:
                LOGGER.debug(f'Got ARG{i+1}={repr(arg)}')
                handle_query(workflow, arg, subtitle_prefix=f'[ARG{i+1}] ')

        ## clipboard:
        clipboard = get_clipboard_data()
        if clipboard:
            LOGGER.debug(f'Got clipboard={repr(clipboard)}')
            handle_query(workflow, clipboard, subtitle_prefix='[CLIPBOARD] ', silence_errors=True)

        ## now:
        handle_now(workflow)

    except Exception as exc:
        LOGGER.error(f'Error: {exc}')
        display_item(workflow, f'Error: {exc}', str(exc), str(exc))

    LOGGER.debug('')
    workflow.send_feedback()  # print results as XML for alfred



def handle_query(workflow:Workflow, query:str, subtitle_prefix:str='', silence_errors:bool=False) -> None:
    """Attempt to handle query as timestamp or datetime, then maybe append to workflow results."""
    if is_number(query):
        ## Try as timestamp:
        try:
            timestamp = float(query)
            handle_query_as_timestamp(workflow, timestamp, subtitle_prefix)
        except Exception as e:
            LOGGER.error(f'Failed reading [{query}] as an epoch timestamp: {e}')
            display_item(workflow, f'{subtitle_prefix} failed!', str(e), f'{subtitle_prefix} {query}')

    else:
        ## Try as "2024-10-07 10:12:34"
        try:
            dt = convert_datestr_to_datetime(query)
        except Exception as e:
            if not silence_errors:
                LOGGER.error(f'Failed parsing [{query}] as a datetime: {e}')
                display_item(workflow, f'{subtitle_prefix} failed!', str(e), f'{subtitle_prefix} {query}')
        else:
            try:
                handle_query_as_datetime(workflow, dt, subtitle_prefix)
            except Exception as e:
                if not silence_errors:
                    LOGGER.error(f'Failed reading [{query}] as a datetime: {e}')
                    display_item(workflow, f'{subtitle_prefix} failed!', str(e), f'{subtitle_prefix} {query}')



def handle_query_as_timestamp(workflow:Workflow, timestamp:float, subtitle_prefix:str) -> None:
    """Converts epoch timestamp to human-readable datetime and adds it to workflow results."""
    datestr, datestr_local, timestamp_unit_name = convert_timestamp_to_datestr(timestamp)
    description = subtitle_prefix + f' 1970 + {repr_number(timestamp)} {timestamp_unit_name}  [local={datestr_local}]'
    LOGGER.debug(f'Displaying: {repr(datestr)} / {repr(description)} for query={repr(timestamp)}')
    display_item(workflow, datestr, description, datestr)


def handle_query_as_datetime(workflow:Workflow, dt:datetime.datetime, subtitle_prefix:str) -> None:
    """Converts datetime to epoch timestamp and adds it to workflow results."""
    # Format the datetime string to use Z instead of +00:00
    datestr = convert_datetime_to_datestr(dt)
    description = f'{subtitle_prefix} {datestr} - 1970Z as seconds'
    seconds_since_epoch: float = convert_datetime_to_timestamp(dt)  # ie, timestamp
    display_item(workflow, repr_number(seconds_since_epoch), description, repr_number(seconds_since_epoch))


def handle_now(workflow) -> None:
    """Adds current timestamp to workflow results."""
    now_timestamp_str = str(int(time.time()))
    #now_timestamp_str = str(int(convert_datetime_to_timestamp(datetime.datetime.now(datetime.timezone.utc))))  # equivalent
    display_item(workflow, now_timestamp_str, f'[NOW] now - 1970Z as seconds', now_timestamp_str)






### time conversions:
def convert_timestamp_to_datestr(timestamp:float) -> Tuple[str, str, str]:
    """Converts timestamp to human-readable datetime string with subsecond precision."""
    seconds, timestamp_unit_name = convert_timestamp_to_seconds(timestamp)
    dt = datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc)
    datestr = convert_datetime_to_datestr(dt)
    datestr_local = datetime.datetime.fromtimestamp(seconds).isoformat()
    LOGGER.debug(f'convert_timestamp_to_datetime({timestamp}) -> {timestamp_unit_name} -> seconds={seconds} -> datestr={datestr}')
    return (datestr, datestr_local, timestamp_unit_name)

def convert_datetime_to_datestr(dt:datetime.datetime) -> str:
    """Converts datetime to human-readable datetime string with subsecond precision."""
    datestr = dt.isoformat()
    # Replace +00:00 with Z
    if datestr.endswith('+00:00'):
        datestr = datestr.replace('+00:00', 'Z')
    return datestr

def convert_datetime_to_timestamp(dt:datetime.datetime) -> float:
    """Converts datetime to epoch timestamp."""
    return dt.timestamp()

def convert_datestr_to_datetime(datestr:str) -> datetime.datetime:
    """Converts date string to datetime object."""
    match = re.fullmatch(r'^(\d{4}-\d{2}-\d{2})?[ T]?((\d{2}:\d{2})(:\d{2})?(\.\d+)?)?Z?$', datestr)
    if match and (match.group(1) or match.group(2)):
        date, time, hour_minutes, seconds, subseconds = match.groups()
        if date or time:
            dt = datetime.datetime.strptime(
                (date or datetime.datetime.now().strftime('%Y-%m-%d')) + ' ' +
                (hour_minutes or '00:00') + (seconds or ':00') +
                ('.000000' if subseconds is None else subseconds[:7]),
                '%Y-%m-%d %H:%M:%S.%f'
            ).replace(tzinfo=datetime.timezone.utc)
            return dt
    raise Exception(f'Failed to parse date string: {datestr}')


def convert_timestamp_to_seconds(timestamp:float) -> Tuple[float, str]:
    """
    Converts timestamp (which might be seconds, ms, us, ns) to seconds.
    Assumes that you didn't intend to use the year 2286.

    """
    MAX_SECONDS_TIMESTAMP = 10000000000  # Occurs in 2286, but /1000 happens on 1970-04-26.  Nice!
    divisors = {'seconds': 1, 'ms': 1e3, 'us': 1e6, 'ns': 1e9}
    for divisor_name, divisor in divisors.items():
        if abs(timestamp) / divisor < MAX_SECONDS_TIMESTAMP:
            return (timestamp / divisor, divisor_name)
    return (timestamp / divisors['ns'], 'ns')


### utilities:

def is_number(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False
    
def repr_number(n: float) -> str:
    if n.is_integer():
        return str(int(n))
    else:
        return str(n)

def get_clipboard_data() -> str:
    return str(subprocess.check_output(['pbpaste']).decode())

def display_item(workflow, title:str, subtitle:str, arg:str) -> None:
    workflow.add_item(title=title, subtitle=subtitle, arg=arg, valid=True, icon=ICON_CLOCK)



if __name__ == u"__main__":
    if '--test' in sys.argv:
        def convert_datestr_to_datestr(datestr:str) -> str:
            return convert_timestamp_to_datestr(convert_datetime_to_timestamp(convert_datestr_to_datetime(datestr)))[0]
        assert_eq('1970-01-01T00:00:01Z', convert_datestr_to_datestr('1970-01-01T00:00:01Z'), convert_timestamp_to_datestr(1)[0])  # test round trip: datestr -> datetime -> timestamp -> datestr
        assert_eq('2024-04-08T00:00:00Z', convert_datestr_to_datestr('2024-04-08T00:00:00Z'), convert_timestamp_to_datestr(1712534400)[0], convert_timestamp_to_datestr(1712534400*1e3)[0])  # test ms timestamp
        assert_eq('1969-12-31T23:59:58.770000Z', convert_datestr_to_datestr('1969-12-31T23:59:58.770Z'), convert_timestamp_to_datestr(-1.23)[0])  # test negative fractional timestamp
        sys.exit(0)

    wf = Workflow()
    if sys.stdout.isatty():
        LOGGER = TerminalLogger()
    else:
        LOGGER = wf.logger   
    sys.exit(wf.run(main))
