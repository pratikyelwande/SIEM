import nmap
import json
import argparse
import socket
import re
import sys
from urllib.parse import urlparse
from datetime import datetime

# Security validation patterns
IP_PATTERN = r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$"
DOMAIN_PATTERN = r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.[A-Za-z0-9-]{1,63})*$"

def validate_target(target):
    """Validate input target against IP and domain patterns"""
    if re.match(IP_PATTERN, target):
        return True
    domain_part = urlparse(target).hostname or target.split('/')[0]
    if re.match(DOMAIN_PATTERN, domain_part):
        return True
    raise ValueError(f"Invalid target format: {target}")

def get_scan_arguments(scan_type=None):
    scan_types = {
        # Host Discovery
        'ping_scan': '-sn',
        'arp_discovery': '-PR',
        'udp_ping': '-PU',
        'sctp_ping': '-PY',

        # Port Scanning
        'syn_scan': '-sS',
        'tcp_connect': '-sT',
        'udp_scan': '-sU',
        'ack_scan': '-sA',
        'window_scan': '-sW',
        'maimon_scan': '-sM',

        # Version Detection
        'version_all': '-sV --version-all',
        'version_intense': '-sV --version-intensity 5',

        # OS Detection
        'os_detection': '-O',
        'os_aggressive': '-O --osscan-guess',

        # Script Scans
        'vuln_scan': '--script vuln',
        'exploit_scan': '--script exploit',
        'discovery_scan': '--script discovery',
        'auth_scan': '--script auth',
        'brute_scan': '--script brute',
        'malware_scan': '--script malware',

        # Comprehensive Scans
        'full_scan': '-p- -A -T4',
        'quick_scan': '-T4 -F',
        'stealth_scan': '-sS -T2 -f --data-length 24',
        'intense_scan': '-T4 -A -v',
        'vuln_full': '-sV --script vuln -p-',

        # Timing Templates
        'paranoid': '-T0',
        'sneaky': '-T1',
        'polite': '-T2',
        'normal': '-T3',
        'aggressive': '-T4',
        'insane': '-T5',
    }
    if scan_type is None:
        return scan_types
    return scan_types.get(scan_type, '-sS -T4')

def get_ip_from_url(url):
    try:
        parsed_url = urlparse(url)
        domain = parsed_url.hostname if parsed_url.scheme else url.split('/')[0]
        validate_target(domain)
        return socket.gethostbyname(domain)
    except Exception as e:
        raise ValueError(f"Resolution error: {str(e)}")

def format_nmap_data(scan_data):
    formatted = {}
    for host in scan_data.all_hosts():
        formatted[host] = {
            'status': scan_data[host].state(),
            'hostnames': scan_data[host].hostnames(),
            'vendor': scan_data[host].get('vendor', {}),
            'os': scan_data[host].get('osmatch', []),
            'protocols': {}
        }

        for proto in scan_data[host].all_protocols():
            formatted[host]['protocols'][proto] = {}
            ports = scan_data[host][proto].keys()

            for port in ports:
                port_info = scan_data[host][proto][port]
                formatted[host]['protocols'][proto][str(port)] = {
                    'state': port_info['state'],
                    'service': port_info['name'],
                    'version': port_info.get('version', ''),
                    'product': port_info.get('product', ''),
                    'extrainfo': port_info.get('extrainfo', ''),
                    'cpe': port_info.get('cpe', ''),
                    'scripts': []
                }

                if 'script' in port_info:
                    for script, output in port_info['script'].items():
                        formatted[host]['protocols'][proto][str(port)]['scripts'].append({
                            'id': script,
                            'output': output
                        })
    return formatted

def scan_target(target, scan_type='quick_scan'):
    scan_meta = {
        'scan_type': scan_type,
        'start_time': datetime.now().isoformat(),
        'status': 'initiated',
        'error': None,
        'arguments': ''
    }

    try:
        # Input validation and resolution
        if any(target.startswith(scheme) for scheme in ['http://', 'https://']):
            target = get_ip_from_url(target)
        elif '.' in target and not target.replace('.', '').isdigit():
            target = get_ip_from_url(target)

        validate_target(target)

        nm = nmap.PortScanner()
        args = get_scan_arguments(scan_type)
        scan_meta['arguments'] = args
        scan_meta['status'] = 'running'

        nm.scan(hosts=target, arguments=args)

        results = {
            'metadata': scan_meta,
            'data': format_nmap_data(nm),
            'stats': {
                'hosts_up': len(nm.all_hosts()),
                'services_found': sum(len(nm[host][proto]) for host in nm.all_hosts() for proto in nm[host].all_protocols())
            }
        }

        scan_meta['status'] = 'completed'
        scan_meta['end_time'] = datetime.now().isoformat()
        return results

    except Exception as e:
        scan_meta['status'] = 'failed'
        scan_meta['error'] = str(e)
        scan_meta['end_time'] = datetime.now().isoformat()
        return {'metadata': scan_meta, 'data': {}, 'stats': {}}

def main():
    try:
        parser = argparse.ArgumentParser(description='Enterprise Nmap Scanner')
        parser.add_argument('target', help='Target IP, domain, or URL')
        parser.add_argument('--type',
                            choices=get_scan_arguments().keys(),
                            default='quick_scan',
                            help='Type of scan to perform')
        parser.add_argument('--output', help='Output file (optional)')

        args = parser.parse_args()

        result = scan_target(args.target, args.type)

        if args.output:
            with open(args.output, 'w') as f:
                json.dump(result, f, indent=2)
        else:
            print(json.dumps(result, indent=2))

    except Exception as e:
        error_result = {
            'metadata': {
                'scan_type': args.type if 'args' in locals() else 'unknown',
                'status': 'failed',
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            },
            'data': {},
            'stats': {}
        }
        print(json.dumps(error_result, indent=2))
        sys.exit(1)

if __name__ == "__main__":
    main()