"""
CS 35201 Computer Communication Networks - Final Project
Bucket Catch - CLIENT (Windows / Linux, uses the `keyboard` library)

Built on the 3-SocketGameInput/GameClient.py starter code.
Reads WASD / arrow keys and sends them to the server.

Controls:  W A S D or arrow keys = move bucket
           R = restart after game over
           Q = quit

Run:  python GameClient.py <server_ip>
      e.g. python GameClient.py 192.168.1.25
(On Linux the keyboard library needs sudo.)
"""

import socket
import sys
import time

import keyboard

PORT = 5000

# key on the keyboard -> character sent to the server
KEYS = {
    'w': 'w', 'up': 'w',
    's': 's', 'down': 's',
    'a': 'a', 'left': 'a',
    'd': 'd', 'right': 'd',
}


def client_program():
    if len(sys.argv) > 1:
        host = sys.argv[1]
    else:
        host = input("Server IP (shown on the server screen): ").strip()

    print(f"trying to connect to server {host}:{PORT}")
    client_socket = socket.socket()
    client_socket.connect((host, PORT))
    client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("Connected. WASD/arrows to move, R to restart, Q to quit.")

    restartHeld = False
    playing = True
    while playing:
        sent = set()
        for key, msg in KEYS.items():
            if keyboard.is_pressed(key) and msg not in sent:
                client_socket.send(msg.encode())
                sent.add(msg)       # don't double-send if W and Up are both held

        # send restart once per press, not every loop
        if keyboard.is_pressed('r'):
            if not restartHeld:
                client_socket.send('r'.encode())
            restartHeld = True
        else:
            restartHeld = False

        if keyboard.is_pressed('q'):
            client_socket.send('q'.encode())
            playing = False

        time.sleep(0.03)            # about 33 updates per second

    client_socket.close()


if __name__ == '__main__':
    client_program()
