import time


def log(message):
    """Log a message to the log file."""
    print(message)  # Print to console for immediate feedback
    with open("log.txt", "a") as log_file:
        log_file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {message}\n")

def error(message):
    """Log a message to the log file."""
    print(f"Error: {message}")  # Print to console for immediate feedback
    with open("log.txt", "a") as log_file:
        log_file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - Error: {message}\n")