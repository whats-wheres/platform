from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import datetime, timedelta
from users.models import UserProfile, MonthlyUsage, APIUsage
from django.db.models import Count, Avg, Sum
import csv
import os

class Command(BaseCommand):
    help = 'Generate comprehensive usage analytics report'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--month',
            type=str,
            help='Month to generate report for (YYYY-MM format, default: current month)'
        )
        parser.add_argument(
            '--output',
            type=str,
            default='usage_report.csv',
            help='Output file name (default: usage_report.csv)'
        )
        parser.add_argument(
            '--include-details',
            action='store_true',
            help='Include detailed per-user breakdown'
        )
    
    def handle(self, *args, **options):
        # Parse month parameter
        if options['month']:
            try:
                year, month = options['month'].split('-')
                report_date = datetime(int(year), int(month), 1).date()
            except ValueError:
                self.stdout.write(
                    self.style.ERROR('Invalid month format. Use YYYY-MM')
                )
                return
        else:
            now = timezone.now()
            report_date = now.replace(day=1).date()
        
        output_file = options['output']
        include_details = options['include_details']
        
        self.stdout.write(f"Generating usage report for {report_date.strftime('%B %Y')}")
        
        # Get monthly usage data
        monthly_usage = MonthlyUsage.objects.filter(month=report_date)
        
        if not monthly_usage.exists():
            self.stdout.write(
                self.style.WARNING(f'No usage data found for {report_date.strftime("%B %Y")}')
            )
            return
        
        # Generate summary statistics
        summary_stats = self._generate_summary(monthly_usage, report_date)
        
        # Generate tier breakdown
        tier_breakdown = self._generate_tier_breakdown(monthly_usage)
        
        # Write report to CSV
        self._write_csv_report(
            output_file, 
            summary_stats, 
            tier_breakdown, 
            monthly_usage if include_details else None,
            report_date
        )
        
        self.stdout.write(
            self.style.SUCCESS(f'Usage report generated: {output_file}')
        )
    
    def _generate_summary(self, monthly_usage, report_date):
        """Generate summary statistics"""
        total_users = monthly_usage.count()
        
        # Calculate totals
        totals = monthly_usage.aggregate(
            total_searches=Sum('search_count'),
            total_api_calls=Sum('api_call_count'),
            total_exports=Sum('export_count'),
            total_overage=Sum('overage_charges')
        )
        
        # Calculate averages
        averages = {
            'avg_searches_per_user': totals['total_searches'] / max(total_users, 1),
            'avg_api_calls_per_user': totals['total_api_calls'] / max(total_users, 1),
            'avg_exports_per_user': totals['total_exports'] / max(total_users, 1)
        }
        
        # Active users (users with any activity)
        active_users = monthly_usage.filter(
            search_count__gt=0
        ).count()
        
        api_users = monthly_usage.filter(
            api_call_count__gt=0
        ).count()
        
        return {
            'report_month': report_date.strftime('%B %Y'),
            'total_users': total_users,
            'active_users': active_users,
            'api_users': api_users,
            'activity_rate': (active_users / max(total_users, 1)) * 100,
            **totals,
            **averages
        }
    
    def _generate_tier_breakdown(self, monthly_usage):
        """Generate breakdown by subscription tier"""
        tier_stats = {}
        
        for tier in ['free', 'pro', 'enterprise']:
            tier_usage = monthly_usage.filter(user__profile__subscription_tier=tier)
            
            if tier_usage.exists():
                stats = tier_usage.aggregate(
                    user_count=Count('user'),
                    total_searches=Sum('search_count'),
                    total_api_calls=Sum('api_call_count'),
                    total_exports=Sum('export_count'),
                    total_overage=Sum('overage_charges')
                )
                
                # Calculate per-user averages
                user_count = stats['user_count']
                stats['avg_searches'] = stats['total_searches'] / max(user_count, 1)
                stats['avg_api_calls'] = stats['total_api_calls'] / max(user_count, 1)
                stats['avg_exports'] = stats['total_exports'] / max(user_count, 1)
                
                tier_stats[tier] = stats
            else:
                tier_stats[tier] = {
                    'user_count': 0,
                    'total_searches': 0,
                    'total_api_calls': 0,
                    'total_exports': 0,
                    'total_overage': 0,
                    'avg_searches': 0,
                    'avg_api_calls': 0,
                    'avg_exports': 0
                }
        
        return tier_stats
    
    def _write_csv_report(self, filename, summary, tier_breakdown, detailed_usage, report_date):
        """Write comprehensive report to CSV file"""
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            
            # Write header
            writer.writerow([f'WhatsWhere Usage Report - {summary["report_month"]}'])
            writer.writerow(['Generated at:', timezone.now().strftime('%Y-%m-%d %H:%M:%S')])
            writer.writerow([])
            
            # Write summary section
            writer.writerow(['SUMMARY STATISTICS'])
            writer.writerow(['Metric', 'Value'])
            writer.writerow(['Total Users', summary['total_users']])
            writer.writerow(['Active Users', summary['active_users']])
            writer.writerow(['API Users', summary['api_users']])
            writer.writerow(['Activity Rate', f"{summary['activity_rate']:.1f}%"])
            writer.writerow(['Total Searches', summary['total_searches']])
            writer.writerow(['Total API Calls', summary['total_api_calls']])
            writer.writerow(['Total Exports', summary['total_exports']])
            writer.writerow(['Total Overage Charges', f"${summary['total_overage']:.2f}"])
            writer.writerow(['Avg Searches per User', f"{summary['avg_searches_per_user']:.1f}"])
            writer.writerow(['Avg API Calls per User', f"{summary['avg_api_calls_per_user']:.1f}"])
            writer.writerow(['Avg Exports per User', f"{summary['avg_exports_per_user']:.1f}"])
            writer.writerow([])
            
            # Write tier breakdown
            writer.writerow(['TIER BREAKDOWN'])
            writer.writerow(['Tier', 'Users', 'Searches', 'API Calls', 'Exports', 'Overage', 'Avg Searches', 'Avg API Calls', 'Avg Exports'])
            
            for tier, stats in tier_breakdown.items():
                writer.writerow([
                    tier.title(),
                    stats['user_count'],
                    stats['total_searches'],
                    stats['total_api_calls'],
                    stats['total_exports'],
                    f"${stats['total_overage']:.2f}",
                    f"{stats['avg_searches']:.1f}",
                    f"{stats['avg_api_calls']:.1f}",
                    f"{stats['avg_exports']:.1f}"
                ])
            
            # Write detailed usage if requested
            if detailed_usage:
                writer.writerow([])
                writer.writerow(['DETAILED USER USAGE'])
                writer.writerow([
                    'Username', 'Email', 'Tier', 'Searches', 'API Calls', 
                    'Exports', 'Overage', 'Last Updated'
                ])
                
                for usage in detailed_usage.select_related('user', 'user__profile'):
                    writer.writerow([
                        usage.user.username,
                        usage.user.email,
                        usage.user.profile.subscription_tier,
                        usage.search_count,
                        usage.api_call_count,
                        usage.export_count,
                        f"${usage.overage_charges:.2f}",
                        usage.last_updated.strftime('%Y-%m-%d %H:%M')
                    ])
        
        # Also create a summary JSON file
        import json
        summary_file = filename.replace('.csv', '_summary.json')
        
        with open(summary_file, 'w') as jsonfile:
            json.dump({
                'summary': summary,
                'tier_breakdown': tier_breakdown,
                'generated_at': timezone.now().isoformat()
            }, jsonfile, indent=2, default=str)
        
        self.stdout.write(f'Summary JSON also saved as: {summary_file}')