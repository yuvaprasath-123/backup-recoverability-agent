from .decision_logic import evaluate_recoverability

if __name__ == "__main__":
    backup_id = "BKP_106"

    result = evaluate_recoverability(backup_id)
    print(result)
