"""
run_collection.py
Main runner script for GitHub metrics collection.

This script provides a convenient way to run both RQ1 and RQ2 collection
scripts in sequence, or individually based on user choice.
"""

import sys
import os
import argparse
from datetime import datetime

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


def print_header():
    """Print script header."""
    print("\n" + "="*70)
    print("GitHub Metrics Collection for OSS Game Engine Research")
    print("="*70)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")


def print_separator():
    """Print section separator."""
    print("\n" + "="*70 + "\n")


def run_rq1(dry_run: bool = False, no_resume: bool = False, quiet: bool = False):
    """
    Run RQ1 temporal analysis collection.

    Args:
        dry_run: If True, use --dry-run mode
        no_resume: If True, start fresh without checkpoint
        quiet: If True, reduce verbosity
    """
    print_separator()
    print("Starting RQ1: Temporal Analysis (Historical Metrics)")
    print_separator()

    from scripts.collection import collect_rq1_metrics

    # Build sys.argv for the script
    argv = ['collect_rq1_metrics.py']
    if dry_run:
        argv.append('--dry-run')
    if no_resume:
        argv.append('--no-resume')
    if quiet:
        argv.append('--quiet')

    # Replace sys.argv temporarily
    old_argv = sys.argv
    sys.argv = argv

    try:
        collect_rq1_metrics.main()
        return True
    except SystemExit as e:
        if e.code == 0:
            return True
        else:
            return False
    except Exception as e:
        print(f"\n❌ RQ1 collection failed: {e}")
        return False
    finally:
        sys.argv = old_argv


def run_rq2(dry_run: bool = False, quiet: bool = False):
    """
    Run RQ2 cross-sectional analysis collection.

    Args:
        dry_run: If True, use --dry-run mode
        quiet: If True, reduce verbosity
    """
    print_separator()
    print("Starting RQ2: Cross-Sectional Analysis (Current Metrics)")
    print_separator()

    from scripts.collection import collect_rq2_metrics

    # Build sys.argv for the script
    argv = ['collect_rq2_metrics.py']
    if dry_run:
        argv.append('--dry-run')
    if quiet:
        argv.append('--quiet')

    # Replace sys.argv temporarily
    old_argv = sys.argv
    sys.argv = argv

    try:
        collect_rq2_metrics.main()
        return True
    except SystemExit as e:
        if e.code == 0:
            return True
        else:
            return False
    except Exception as e:
        print(f"\n❌ RQ2 collection failed: {e}")
        return False
    finally:
        sys.argv = old_argv


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Run GitHub metrics collection for OSS research",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run both RQ1 and RQ2 in sequence
  python run_collection.py --both

  # Run only RQ1
  python run_collection.py --rq1

  # Run only RQ2
  python run_collection.py --rq2

  # Dry run (test without API calls)
  python run_collection.py --both --dry-run

  # Run both in quiet mode
  python run_collection.py --both --quiet
        """
    )

    # What to run
    parser.add_argument(
        '--rq1',
        action='store_true',
        help='Run RQ1 temporal analysis only'
    )

    parser.add_argument(
        '--rq2',
        action='store_true',
        help='Run RQ2 cross-sectional analysis only'
    )

    parser.add_argument(
        '--both',
        action='store_true',
        help='Run both RQ1 and RQ2 in sequence'
    )

    # Options
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Test run without making API calls (uses mock data)'
    )

    parser.add_argument(
        '--no-resume',
        action='store_true',
        help='(RQ1 only) Start fresh, ignore existing checkpoint'
    )

    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Reduce output verbosity'
    )

    args = parser.parse_args()

    # Determine what to run
    run_rq1_flag = args.rq1 or args.both
    run_rq2_flag = args.rq2 or args.both

    if not run_rq1_flag and not run_rq2_flag:
        print("\n❌ Error: Please specify --rq1, --rq2, or --both")
        parser.print_help()
        sys.exit(1)

    # Print header
    print_header()

    # Track results
    start_time = datetime.now()
    results = {}

    # Run RQ1 if requested
    if run_rq1_flag:
        success = run_rq1(
            dry_run=args.dry_run,
            no_resume=args.no_resume,
            quiet=args.quiet
        )
        results['RQ1'] = success

    # Run RQ2 if requested
    if run_rq2_flag:
        success = run_rq2(
            dry_run=args.dry_run,
            quiet=args.quiet
        )
        results['RQ2'] = success

    # Print final summary
    end_time = datetime.now()
    duration = end_time - start_time

    print_separator()
    print("FINAL SUMMARY")
    print_separator()

    for name, success in results.items():
        status = "✅ Success" if success else "❌ Failed"
        print(f"{name}: {status}")

    print(f"\nTotal time: {duration}")
    print(f"Completed at: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")

    # Exit with appropriate code
    if all(results.values()):
        print("\n✅ All collections completed successfully!")
        sys.exit(0)
    else:
        print("\n⚠️  Some collections failed. Check error logs for details.")
        sys.exit(1)


if __name__ == "__main__":
    main()
