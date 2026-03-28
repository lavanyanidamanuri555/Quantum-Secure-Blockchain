import QuantumEncryption
from QuantumEncryption import *

'''
with open("concept.txt", "rb") as file:
    message = file.read()
file.close()
key = computeQuantumKeys(message)
iv, ciphertext = quantumEncryptMessage(message, key, "enc.txt")
print(iv)
print(ciphertext)
'''
plain_text = quantumDecryptMessage("enc.txt")
print(plain_text.decode())

