import argparse
from colorama import init, Fore, Style
from tracker import (
    add_task,
    complete_task,
    remove_task,
    get_incomplete_tasks,
    add_habit,
    complete_habit,
    get_summary
)
from scoring import score_day

init()

def main():
    parser = argparse.ArgumentParser(prog="Execution OS")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # TASK COMMANDS
    p_add_task = sub.add_parser("add-task")
    p_add_task.add_argument("name")
    p_add_task.add_argument("--impact", choices=["normal", "high"], default="normal")

    p_complete_task = sub.add_parser("complete-task")
    p_complete_task.add_argument("name")

    p_remove_task = sub.add_parser("remove-task")
    p_remove_task.add_argument("name")

    sub.add_parser("incomplete")

    # HABIT COMMANDS
    p_add_habit = sub.add_parser("add-habit")
    p_add_habit.add_argument("name")

    p_complete_habit = sub.add_parser("complete-habit")
    p_complete_habit.add_argument("name")

    sub.add_parser("summary")

    args = parser.parse_args()

    if args.cmd == "add-task":
        add_task(args.name, args.impact)
        print(f"Added task: {args.name} (impact={args.impact})")

    elif args.cmd == "complete-task":
        print("Completed." if complete_task(args.name) else "Task not found.")

    elif args.cmd == "remove-task":
        print("Removed." if remove_task(args.name) else "Task not found.")

    elif args.cmd == "incomplete":
        tasks = get_incomplete_tasks()
        print("\nIncomplete Tasks:")
        for t in tasks:
            color = Fore.RED if t.get("impact") == "high" else Fore.YELLOW
            print(color + f"  ❌ {t['name']} ({t['impact']})" + Style.RESET_ALL)

    elif args.cmd == "add-habit":
        add_habit(args.name)
        print(f"Added habit: {args.name}")

    elif args.cmd == "complete-habit":
        print("Completed." if complete_habit(args.name) else "Habit not found.")

    elif args.cmd == "summary":
        data = get_summary()
        score, _, _ = score_day(data)

        print(f"\nDate: {data['date']}")
        print("\nTasks:")
        for t in data["tasks"]:
            if t["completed"]:
                color = Fore.GREEN
            elif t.get("impact") == "high":
                color = Fore.RED
            else:
                color = Fore.YELLOW

            status = "✅" if t["completed"] else "❌"
            print(color + f"  {status} {t['name']} ({t['impact']})" + Style.RESET_ALL)

        print("\nHabits:")
        for h in data["habits"]:
            color = Fore.GREEN if h["completed"] else Fore.YELLOW
            status = "✅" if h["completed"] else "❌"
            print(color + f"  {status} {h['name']} (streak={h['streak']})" + Style.RESET_ALL)

        print(f"\nScore: {score}")

if __name__ == "__main__":
    main()