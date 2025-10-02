#!/usr/bin/env python3
"""
Deployment Status Dashboard
Purpose: Real-time deployment progress monitoring and status dashboard
References: All phase result files and deployment logs
"""

import json
import os
import sys
import argparse
from datetime import datetime, timedelta
from pathlib import Path
import time

class DeploymentStatusDashboard:
    def __init__(self, project_root=None):
        self.project_root = Path(project_root or os.getcwd())
        self.log_dir = Path(os.environ.get('DEPLOY_LOG_DIR', self.project_root / 'logs' / 'deployment'))
        self.phase_results = {}
        self.deployment_status = None
        
    def load_phase_results(self):
        """Load results from all deployment phases"""
        phases = ['1', '2', '3', '4', '5', '6']
        
        for phase in phases:
            result_file = self.log_dir / f'phase-{phase}-results.json'
            if result_file.exists():
                try:
                    with open(result_file, 'r') as f:
                        self.phase_results[phase] = json.load(f)
                except json.JSONDecodeError:
                    self.phase_results[phase] = {'error': 'Invalid JSON'}
            else:
                self.phase_results[phase] = None
    
    def load_deployment_status(self):
        """Load overall deployment status"""
        status_file = self.log_dir / 'deployment-status.json'
        if status_file.exists():
            try:
                with open(status_file, 'r') as f:
                    self.deployment_status = json.load(f)
            except json.JSONDecodeError:
                self.deployment_status = {'error': 'Invalid JSON'}
    
    def calculate_phase_summary(self, phase_data):
        """Calculate summary statistics for a phase"""
        if not phase_data or 'error' in phase_data:
            return {
                'status': 'ERROR',
                'operations': 0,
                'successes': 0,
                'failures': 0,
                'success_rate': 0,
                'duration': 0
            }
        
        summary = phase_data.get('summary', {})
        
        # Prefer canonical 'operations' key
        operations = phase_data.get('operations')
        
        # Legacy fallback: find any *operations key if canonical 'operations' is None
        if operations is None:
            operations_key = None
            for key in phase_data.keys():
                if 'operations' in key and isinstance(phase_data[key], list):
                    operations_key = key
                    operations = phase_data[operations_key]
                    break
        
        if operations:
            successes = sum(1 for op in operations if op.get('status') == 'SUCCESS')
            failures = sum(1 for op in operations if op.get('status') == 'FAIL')
            total = len(operations)
            
            # Prefer canonical duration_seconds, fallback to duration, then 0
            duration = summary.get('duration_seconds', summary.get('duration', 0))
            
            return {
                'status': 'COMPLETED' if failures == 0 and total > 0 else 'FAILED' if failures > 0 else 'PENDING',
                'operations': total,
                'successes': successes,
                'failures': failures,
                'success_rate': round((successes / total * 100) if total > 0 else 0, 1),
                'duration': duration
            }
        
        # Fallback to summary data when no operations array found
        return {
            'status': 'IN_PROGRESS' if 'start_time' in phase_data else 'PENDING',
            'operations': summary.get('total_operations', 0),
            'successes': summary.get('successes', 0),
            'failures': summary.get('failures', 0),
            'success_rate': summary.get('success_rate', 0),
            'duration': summary.get('duration_seconds', summary.get('duration', 0))
        }
    
    def get_deployment_progress(self):
        """Calculate overall deployment progress"""
        completed_phases = 0
        total_phases = 6
        
        for phase in ['1', '2', '3', '4', '5', '6']:
            phase_data = self.phase_results.get(phase)
            if phase_data and phase_data.get('summary', {}).get('end_time'):
                completed_phases += 1
        
        return {
            'completed_phases': completed_phases,
            'total_phases': total_phases,
            'progress_percentage': round((completed_phases / total_phases) * 100, 1)
        }
    
    def format_duration(self, seconds):
        """Format duration in seconds to readable format"""
        if seconds < 60:
            return f"{int(seconds)}s"
        elif seconds < 3600:
            minutes = int(seconds // 60)
            secs = int(seconds % 60)
            return f"{minutes}m {secs}s"
        else:
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            return f"{hours}h {minutes}m"
    
    def display_dashboard(self, continuous=False):
        """Display the deployment status dashboard"""
        while True:
            # Clear screen
            os.system('cls' if os.name == 'nt' else 'clear')
            
            # Reload data
            self.load_phase_results()
            self.load_deployment_status()
            
            # Header
            print("=" * 80)
            print("         DATABASE NORMALISATION DEPLOYMENT STATUS")
            print("=" * 80)
            print(f"Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"Log Directory: {self.log_dir}")
            print()
            
            # Overall progress
            progress = self.get_deployment_progress()
            print(f"📊 DEPLOYMENT PROGRESS")
            print(f"   Completed Phases: {progress['completed_phases']}/{progress['total_phases']}")
            print(f"   Progress: {progress['progress_percentage']}%")
            
            # Progress bar
            bar_length = 50
            filled = int(bar_length * progress['progress_percentage'] / 100)
            bar = "█" * filled + "░" * (bar_length - filled)
            print(f"   [{bar}] {progress['progress_percentage']}%")
            print()
            
            # Phase status
            print("🔄 PHASE STATUS")
            print("   Phase | Status      | Operations | Success Rate | Duration")
            print("   ------|-------------|------------|--------------|----------")
            
            total_ops = 0
            total_successes = 0
            total_failures = 0
            
            phase_names = {
                '1': 'Validation',
                '2': 'Backup',
                '3': 'Database',
                '4': 'Application',
                '5': 'Validation',
                '6': 'Go-Live'
            }
            
            for phase in ['1', '2', '3', '4', '5', '6']:
                phase_data = self.phase_results.get(phase)
                summary = self.calculate_phase_summary(phase_data)
                
                # Status emoji
                status_emoji = {
                    'COMPLETED': '✅',
                    'FAILED': '❌',
                    'IN_PROGRESS': '⏳',
                    'PENDING': '⏸️',
                    'ERROR': '🔥'
                }.get(summary['status'], '❓')
                
                total_ops += summary['operations']
                total_successes += summary['successes']
                total_failures += summary['failures']
                
                print(f"   {phase}     | {status_emoji} {summary['status']:<8} | {summary['operations']:<10} | {summary['success_rate']:<11}% | {self.format_duration(summary['duration'])}")
            
            print("   ------|-------------|------------|--------------|----------")
            overall_success_rate = round((total_successes / total_ops * 100) if total_ops > 0 else 0, 1)
            print(f"   TOTAL | {'✅ SUCCESS' if total_failures == 0 and total_ops > 0 else '❌ ISSUES' if total_failures > 0 else '⏸️ PENDING':<11} | {total_ops:<10} | {overall_success_rate:<11}% |")
            print()
            
            # Recent operations
            print("📋 RECENT OPERATIONS")
            recent_ops = []
            
            for phase, phase_data in self.phase_results.items():
                if phase_data and not isinstance(phase_data, dict) or 'error' in (phase_data or {}):
                    continue
                    
                # Find operations key
                ops_key = None
                for key in (phase_data or {}).keys():
                    if 'operations' in key and isinstance(phase_data[key], list):
                        ops_key = key
                        break
                
                if ops_key:
                    for op in phase_data[ops_key][-3:]:  # Last 3 operations per phase
                        recent_ops.append({
                            'phase': f"Phase {phase}",
                            'operation': op.get('operation', 'Unknown'),
                            'status': op.get('status', 'Unknown'),
                            'timestamp': op.get('timestamp', ''),
                            'message': op.get('message', '')
                        })
            
            # Sort by timestamp and show latest 10
            recent_ops.sort(key=lambda x: x['timestamp'], reverse=True)
            
            if recent_ops:
                print("   Time     | Phase   | Operation           | Status  | Message")
                print("   ---------|---------|---------------------|---------|------------------")
                
                for op in recent_ops[:10]:
                    try:
                        timestamp = datetime.fromisoformat(op['timestamp'].replace('Z', '+00:00'))
                        time_str = timestamp.strftime('%H:%M:%S')
                    except:
                        time_str = '??:??:??'
                    
                    status_emoji = {
                        'SUCCESS': '✅',
                        'FAIL': '❌',
                        'WARNING': '⚠️'
                    }.get(op['status'], '❓')
                    
                    operation = op['operation'][:19].ljust(19)
                    message = op['message'][:30] + ('...' if len(op['message']) > 30 else '')
                    
                    print(f"   {time_str} | {op['phase']:<7} | {operation} | {status_emoji} {op['status']:<4} | {message}")
            else:
                print("   No recent operations found")
            
            print()
            
            # System status
            if self.deployment_status:
                print("🖥️  SYSTEM STATUS")
                if 'error' not in self.deployment_status:
                    maintenance_mode = self.deployment_status.get('maintenance_mode', True)
                    services_healthy = self.deployment_status.get('services_healthy', False)
                    
                    print(f"   Maintenance Mode: {'🔒 ENABLED' if maintenance_mode else '🔓 DISABLED'}")
                    print(f"   Services Health:  {'✅ HEALTHY' if services_healthy else '❌ UNHEALTHY'}")
                    
                    if 'database' in self.deployment_status:
                        db_status = self.deployment_status['database']
                        print(f"   Database Status:  {'✅ CONNECTED' if db_status.get('connected') else '❌ DISCONNECTED'}")
                else:
                    print("   ❌ Error loading system status")
            else:
                print("🖥️  SYSTEM STATUS")
                print("   📊 Status data not available")
            
            print()
            print("=" * 80)
            
            if continuous:
                print("Press Ctrl+C to exit continuous monitoring...")
                try:
                    time.sleep(10)  # Update every 10 seconds
                except KeyboardInterrupt:
                    print("\nMonitoring stopped.")
                    break
            else:
                break
    
    def export_status(self, output_file):
        """Export current status to JSON file"""
        self.load_phase_results()
        self.load_deployment_status()
        
        export_data = {
            'timestamp': datetime.now().isoformat(),
            'progress': self.get_deployment_progress(),
            'phase_results': self.phase_results,
            'deployment_status': self.deployment_status,
            'phase_summaries': {}
        }
        
        # Add phase summaries
        for phase, data in self.phase_results.items():
            export_data['phase_summaries'][phase] = self.calculate_phase_summary(data)
        
        with open(output_file, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        print(f"Status exported to: {output_file}")

def main():
    parser = argparse.ArgumentParser(description='Database Normalisation Deployment Status Dashboard')
    parser.add_argument('--project-root', help='Project root directory')
    parser.add_argument('--continuous', '-c', action='store_true', help='Continuous monitoring mode')
    parser.add_argument('--export', help='Export status to JSON file')
    
    args = parser.parse_args()
    
    dashboard = DeploymentStatusDashboard(args.project_root)
    
    try:
        if args.export:
            dashboard.export_status(args.export)
        else:
            dashboard.display_dashboard(args.continuous)
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    except Exception as e:
        print(f"Dashboard error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    main()