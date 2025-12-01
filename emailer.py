#!/usr/bin/env python3
import argparse, os, sys, time
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

load_dotenv()

def parse_args():
    p = argparse.ArgumentParser(
        description="Send a Gmail message using an existing Chrome profile (Selenium)."
    )

    # required profile arguments (already present)
    p.add_argument("--profile-path", required=True, help="Chrome user-data-dir path")
    p.add_argument("--profile-dir", required=True, help="Chrome profile directory name")

    # new optional CLI inputs for email content
    p.add_argument("--subject", "-s", help="Email subject. Falls back to SUBJECT env var or default.")
    p.add_argument("--body", "-b", help=(
        "Email body text. If value is '-' the body will be read from STDIN. "
        "Falls back to BODY env var or default."
    ))
    p.add_argument("--to", "-t", help="Recipient email address. Falls back to TO env var or default.")
    p.add_argument("--body-file", "-f", help="Path to a file to read the email body from.")

    return p.parse_args()


def make_driver(user_data_dir, profile_dir):
    options = webdriver.ChromeOptions()
    options.add_argument(f"--user-data-dir={user_data_dir}")
    options.add_argument(f"--profile-directory={profile_dir}")

    # Required for stable Gmail handling
    options.add_argument("--remote-debugging-port=9222")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")

    return webdriver.Chrome(
        service=ChromeService(ChromeDriverManager().install()),
        options=options
    )


def _get_body_from_args_or_env(args):
    """
    Resolve body in this precedence:
     1) args.body if provided and not '-'
     2) if args.body == '-', read from stdin until EOF
     3) args.body_file if provided (file contents)
     4) environment variable BODY
     5) default fallback string
    """
    if args.body is not None and args.body != "-":
        return args.body

    if args.body == "-":
        # read body from stdin (useful for piping or heredoc)
        print("Reading email body from STDIN. Finish with Ctrl+D (Unix) / Ctrl+Z (Windows) then Enter.")
        body_text = sys.stdin.read()
        return body_text

    if args.body_file:
        try:
            with open(args.body_file, "r", encoding="utf-8") as fh:
                return fh.read()
        except Exception as e:
            print(f"ERROR reading body file '{args.body_file}': {e}")
            sys.exit(1)

    # fallback to environment variable or default
    return os.getenv("BODY") or "This email is sent by Selenium automation."


def main():
    args = parse_args()

    # Subject precedence: CLI -> ENV -> default
    subject = args.subject if args.subject is not None else (os.getenv("SUBJECT") or "Automation Assignment")

    # Body precedence handled by helper
    body = _get_body_from_args_or_env(args)

    # To precedence: CLI -> ENV -> default
    to_addr = args.to if args.to is not None else (os.getenv("TO") or DEFAULT_TO)

    driver = make_driver(args.profile_path, args.profile_dir)
    wait = WebDriverWait(driver, 60)

    try:
        print("Opening Gmail…")
        driver.get("https://mail.google.com/")
        time.sleep(5)

        # ---------------------- COMPOSE ----------------------
        print("Opening Compose box…")
        compose_btn = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), 'Compose')]"))
        )
        compose_btn.click()
        time.sleep(2)

        # ---------------------- TO FIELD ----------------------
        print("Typing TO field…")
        to_box = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//input[@aria-label='To recipients']"))
        )
        to_box.click()
        to_box.send_keys(to_addr)
        time.sleep(1)

        # FIX: Accept suggestion & close autocomplete popup
        to_box.send_keys(Keys.ENTER)
        time.sleep(1)

        # Extra safety: click blank area in compose dialog to close any popup
        try:
            compose_dialog = driver.find_element(By.XPATH, "//div[@role='dialog']")
            compose_dialog.click()
            time.sleep(1)
        except:
            pass

        # ---------------------- SUBJECT ----------------------
        print("Typing SUBJECT…")
        subject_box = wait.until(
            EC.presence_of_element_located((By.XPATH, "//input[@aria-label='Subject']"))
        )
        # safer: focus and type (avoid click interception)
        driver.execute_script("arguments[0].focus();", subject_box)
        time.sleep(0.1)
        subject_box.clear()
        subject_box.send_keys(subject)
        time.sleep(1)

        # ---------------------- BODY -------------------------
        print("Typing BODY…")
        body_box = wait.until(
            EC.presence_of_element_located((By.XPATH, "(//div[@aria-label='Message Body'])[1]"))
        )
        driver.execute_script("arguments[0].focus();", body_box)
        time.sleep(0.1)
        body_box.send_keys(body)
        time.sleep(1)

        # ---------------------- SEND --------------------------
        print("Sending email…")

        # Dismiss possible hovercards/overlays
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        time.sleep(0.2)

        # Use keyboard shortcut instead of clicking the Send button
        body_box.send_keys(Keys.CONTROL, Keys.ENTER)

        # Wait for Gmail confirmation
        wait.until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'Message sent')]"))
        )

        print("\n✔ Email sent via Ctrl+Enter!")
        time.sleep(2)


    except Exception as e:
        print("\n❌ ERROR OCCURRED:")
        print(str(e))
        print("\n⚠ Chrome left open for debugging. Do NOT close terminal.")
        input("Press ENTER to close Chrome…")

    finally:
        driver.quit()


if __name__ == "__main__":
    main()
