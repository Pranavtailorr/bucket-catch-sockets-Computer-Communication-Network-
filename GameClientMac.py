"""
CS 35201 Computer Communication Networks - Final Project
Bucket Catch - CLIENT for macOS (uses pynput, since `keyboard` doesn't work on Mac)

A pynput listener keeps track of which keys are held down, and the main
loop sends them to the server the same way GameClient.py does.

Controls:  W A S D or arrow keys = move bucket
           R = restart after game over
           Q = quit

Run:  python3 GameClientMac.py <server_ip>
macOS will ask for Accessibility / Input Monitoring permission for your
terminal the first time (System Settings > Privacy & Security).
"""

import socket
import sys
import threading
import time

from pynput import keyboard

PORT = 5000

held = set()
heldLock = threading.Lock()
quitRequested = False
restartPressed = False


def key_name(key):
    """Turn a pynput key into the character the server expects."""
    if key == keyboard.Key.up:
        return 'w'
    if key == keyboard.Key.down:
        return 's'
    if key == keyboard.Key.left:
        return 'a'
    if key == keyboard.Key.right:
        return 'd'
    try:
        return key.char.lower() if key.char else None
    except AttributeError:
        return None


def on_press(key):
    global quitRequested, restartPressed
    k = key_name(key)
    with heldLock:
        if k in ('w', 'a', 's', 'd'):
            held.add(k)
        elif k == 'r':
            restartPressed = True
        elif k == 'q':
            quitRequested = True


def on_release(key):
    k = key_name(key)
    with heldLock:
        held.discard(k)


def client_program():
    global restartPressed

    if len(sys.argv) > 1:
        host = sys.argv[1]
    else:
        host = input("Server IP (shown on the server screen): ").strip()

    print(f"trying to connect to server {host}:{PORT}")
    client_socket = socket.socket()
    client_socket.connect((host, PORT))
    client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("Connected. WASD/arrows to move, R to restart, Q to quit.")

    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.start()

    while True:
        with heldLock:
            keys = list(held)
            restart = restartPressed
            restartPressed = False
            stop = quitRequested

        if stop:
            client_socket.send('q'.encode())
            break
        message = ''.join(keys) + ('r' if restart else '')
        if message:
            client_socket.send(message.encode())
        time.sleep(0.03)

    listener.stop()
    client_socket.close()


if __name__ == '__main__':
    client_program()
