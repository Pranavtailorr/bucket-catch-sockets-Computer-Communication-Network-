import socket
import sys
import time

import keyboard

PORT = 5000  # socket server port number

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
    client_socket = socket.socket()  # instantiate
    client_socket.connect((host, PORT))  # connect to the server
    client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("Connected. WASD/arrows to move, R to restart, Q to quit.")

    restartHeld = False
    playing = True
    while playing:
        sent = set()
        for key, msg in KEYS.items():
            if keyboard.is_pressed(key) and msg not in sent:
                client_socket.send(msg.encode())  # send message
                sent.add(msg)

        if keyboard.is_pressed('r'):
            if not restartHeld:
                client_socket.send('r'.encode())
            restartHeld = True
        else:
            restartHeld = False

        if keyboard.is_pressed('q'):
            client_socket.send('q'.encode())
            playing = False

        time.sleep(0.03)

    client_socket.close()  # close the connection


if __name__ == '__main__':
    client_program()
