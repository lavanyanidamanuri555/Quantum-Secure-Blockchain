

from django.shortcuts import render
from datetime import datetime
from django.template import RequestContext
from django.contrib import messages
from django.http import HttpResponse
from django.core.files.storage import FileSystemStorage
from django.core.mail import send_mail
from django.conf import settings as django_settings
import os
from datetime import datetime
import json
from web3 import Web3, HTTPProvider
import pickle
import time
import base64
import QuantumEncryption
from QuantumEncryption import *
import Kyber
from Kyber import *

global username, doctor, prescriptionList, usersList
global contract, web3

# ── Key Store ──────────────────────────────────────────────────────────────
# Maps encrypted filename → hex-encoded AES key.
# Persisted to disk so keys survive server restarts.
KEY_STORE_PATH = 'key_store.json'

def _load_key_store():
    if os.path.exists(KEY_STORE_PATH):
        with open(KEY_STORE_PATH, 'r') as f:
            return json.load(f)
    return {}

def _save_key_store(store):
    with open(KEY_STORE_PATH, 'w') as f:
        json.dump(store, f, indent=2)

def _store_key(filename, key_bytes):
    store = _load_key_store()
    store[filename] = key_bytes.hex()
    _save_key_store(store)

def _get_key(filename):
    """Return key as bytes, or None if not found."""
    store = _load_key_store()
    hex_key = store.get(filename)
    if hex_key is None:
        return None
    return bytes.fromhex(hex_key)

def _get_user_email(name):
    """Return email address for a registered user, or None."""
    for ul in usersList:
        if ul[0] == name:
            return ul[3]
    return None

def _send_key_email(to_email, to_role, filename, key_hex, from_role, from_name):
    """Send the decryption key to the intended recipient."""
    if not to_email:
        return
    subject = f'Healthcare System – Decryption Key for {filename}'
    body = (
        f'Dear {to_role},\n\n'
        f'{from_role} "{from_name}" has uploaded a file that requires your decryption key to access.\n\n'
        f'File Name  : {filename}\n'
        f'Decryption Key : {key_hex}\n\n'
        f'Please use this key on the Download Report page to decrypt and view the file.\n'
        f'Keep this key confidential – without it the file cannot be opened.\n\n'
        f'– Healthcare Quantum Security System'
    )
    try:
        send_mail(subject, body, django_settings.DEFAULT_FROM_EMAIL, [to_email], fail_silently=False)
    except Exception as e:
        print(f'[EMAIL WARNING] Could not send key email to {to_email}: {e}')

#function to call contract
def getContract():
    global contract, web3
    blockchain_address = 'http://127.0.0.1:9545'
    web3 = Web3(HTTPProvider(blockchain_address))
    web3.eth.defaultAccount = web3.eth.accounts[0]
    compiled_contract_path = 'Healthcare.json' #Healthcare contract file
    deployed_contract_address = '0x212F1dCC8511c316E7217e9c6B528a5e7c9324e1' #contract address
    with open(compiled_contract_path) as file:
        contract_json = json.load(file)  # load contract info as JSON
        contract_abi = contract_json['abi']  # fetch contract's abi - necessary to call its functions
    file.close()
    contract = web3.eth.contract(address=deployed_contract_address, abi=contract_abi)
try:
    getContract()
except Exception as e:
    print(f"[WARNING] Blockchain not available: {e}")
    print("[WARNING] Start Truffle blockchain at http://127.0.0.1:9545 before using the app.")

def getUsersList():
    global usersList, contract
    usersList = []
    try:
        count = contract.functions.getUserCount().call()
        for i in range(0, count):
            user = contract.functions.getUsername(i).call()
            password = contract.functions.getPassword(i).call()
            phone = contract.functions.getPhone(i).call()
            email = contract.functions.getEmail(i).call()
            address = contract.functions.getAddress(i).call()
            desc = contract.functions.getDescription(i).call()
            utype = contract.functions.getUserType(i).call()
            usersList.append([user, password, phone, email, address, desc, utype])
    except:
        pass

def getPrescriptionList():
    global prescriptionList, contract
    prescriptionList = []
    try:
        count = contract.functions.getEhrCount().call()
        for i in range(0, count):
            uname = contract.functions.getPatient(i).call()
            docname = contract.functions.getDoctor(i).call()
            disease = contract.functions.getDisease(i).call()
            report = contract.functions.getReport(i).call()
            prescription = contract.functions.getPrescription(i).call()
            ehr_date = contract.functions.getEhrDate(i).call()
            prescriptionList.append([uname, docname, disease, report, prescription, ehr_date])
    except:
        pass
try:
    getUsersList()
    getPrescriptionList()
except Exception as e:
    print(f"[WARNING] Could not load blockchain data: {e}")

def DownloadReport(request):
    """Intermediate page: user must enter their decryption key before downloading."""
    if request.method == 'GET':
        filename = request.GET.get('file', '')
        context = {'filename': filename}
        return render(request, 'DownloadReport.html', context)

def ViewReport(request):
    """POST only: validate the user-supplied key, then serve the decrypted file."""
    if request.method == 'POST':
        filename = request.POST.get('file', '')
        user_key_hex = request.POST.get('key', '').strip()
        file_path = "HealthcareApp/static/files/" + filename

        # Basic input validation
        if not filename or not user_key_hex:
            context = {'filename': filename, 'error': 'File name and decryption key are required.'}
            return render(request, 'DownloadReport.html', context)

        # Convert hex key to bytes
        try:
            user_key = bytes.fromhex(user_key_hex)
        except ValueError:
            context = {'filename': filename, 'error': 'Invalid key format. Please enter the exact key shown after encryption.'}
            return render(request, 'DownloadReport.html', context)

        # Validate against stored key
        stored_key = _get_key(filename)
        if stored_key is None:
            context = {'filename': filename, 'error': 'No key found for this file on the server.'}
            return render(request, 'DownloadReport.html', context)

        if user_key != stored_key:
            context = {'filename': filename, 'error': 'Incorrect decryption key. Access denied. The file remains encrypted.'}
            return render(request, 'DownloadReport.html', context)

        # Key is valid — decrypt and send
        try:
            data = quantumDecryptMessage(file_path, stored_key)
        except Exception:
            context = {'filename': filename, 'error': 'Decryption failed. The file may be corrupt.'}
            return render(request, 'DownloadReport.html', context)

        response = HttpResponse(data, content_type='application/force-download')
        response['Content-Disposition'] = 'attachment; filename=' + filename
        return response
    # If accessed via GET, redirect to the key-entry page
    filename = request.GET.get('file', '')
    return render(request, 'DownloadReport.html', {'filename': filename})

def GeneratePrescriptionAction(request):
    if request.method == 'POST':
        global prescriptionList
        pid = request.POST.get('t1', False)
        prescription = request.POST.get('t2', False)
        filename = request.FILES['t3'].name
        myfile = request.FILES['t3'].read()
        if os.path.exists("HealthcareApp/static/files/"+filename):
            os.remove("HealthcareApp/static/files/"+filename)
        key = computeQuantumKeys(myfile)
        iv, ciphertext = quantumEncryptMessage(myfile, key, "HealthcareApp/static/files/"+filename)
        # Persist key separately (not stored in the file)
        _store_key(filename, key)
        # Send decryption key to the patient via email
        patient_name = prescriptionList[int(pid)][0]
        patient_email = _get_user_email(patient_name)
        _send_key_email(patient_email, 'Patient', filename, key.hex(), 'Doctor', username)
        contract.functions.updatePrescription(int(pid), prescription+"#"+filename).transact()
        pl = prescriptionList[int(pid)]
        pl[4] = prescription+"#"+filename
        context = {
            'data': 'Prescription Updated Successfully',
            'enc_key': key.hex(),
            'enc_filename': filename,
        }
        return render(request, 'DoctorScreen.html', context)

def GeneratePrescription(request):
    if request.method == 'GET':
        global username
        pid = request.GET['pid']
        output = '<tr><td><font size="3" color="black">Appointment&nbsp;ID</td><td><input type="text" name="t1" size="25" value="'+pid+'" readonly/></td></tr>'
        context= {'data':output}
        return render(request,'GeneratePrescription.html', context)    
    
def ViewAppointments(request):
    if request.method == 'GET':
        global username, prescriptionList
        output = '<div style="background: #f8f9fa; padding: 20px; border-radius: 10px; margin: 20px auto; max-width: 95%; overflow-x: auto;">'
        output += '<table style="width: 100%; border-collapse: collapse; background: white; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">'
        output+='<tr style="background: #28a745; color: white;">'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">ID</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Patient</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Disease</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Report</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Prescription</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Date</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Actions</th></tr>'
        for i in range(len(prescriptionList)):
            pl = prescriptionList[i]
            if pl[1] == username and exchangeKeys(pl[0], pl[1]):
                output+='<tr style="background: #ffffff;">'
                output+='<td style="padding: 10px; border: 1px solid #ddd; text-align: center; font-weight: bold; color: #000;">'+str(i+1)+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+str(pl[0])+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+str(pl[2])+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+str(pl[3])+'</td>'
                pres_text = 'Pending' if pl[4] == 'None' else pl[4]
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+pres_text+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000; font-size: 12px;">'+str(pl[5])[:16]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; text-align: center;">'
                output+='<a href="DownloadReport?file='+pl[3]+'" style="background: #007bff; color: white; padding: 6px 12px; border-radius: 4px; text-decoration: none; font-size: 12px; display: inline-block; margin: 2px;">View Report</a>'
                if pl[4] == 'None':
                    output+='<a href="GeneratePrescription?pid='+str(i)+'" style="background: #28a745; color: white; padding: 6px 12px; border-radius: 4px; text-decoration: none; font-size: 12px; display: inline-block; margin: 2px;">Add Prescription</a>'
                output+='</td></tr>'
        output += '</table></div>'
        context= {'data':output}            
        return render(request,'DoctorScreen.html', context)                
        
def ViewPrescription(request):
    if request.method == 'GET':
        global prescriptionList, username
        output = '<div style="background: #f8f9fa; padding: 20px; border-radius: 10px; margin: 20px auto; max-width: 95%; overflow-x: auto;">'
        output += '<table style="width: 100%; border-collapse: collapse; background: white; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">'
        output+='<tr style="background: #007bff; color: white;">'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Doctor</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Disease</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Report</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Prescription</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">File</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Date</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Download</th></tr>'
        for i in range(len(prescriptionList)):
            pl = prescriptionList[i]
            if pl[0] == username:
                prescription = pl[4]
                pres = "Pending"
                fname = "-"
                if prescription != 'None':
                    arr = prescription.split("#")
                    pres = arr[0]
                    fname = arr[1]
                output+='<tr style="background: #ffffff;">'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+pl[1]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+pl[2]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+pl[3]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+pres+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+fname+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000; font-size: 12px;">'+pl[5][:16]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; text-align: center;">'
                if prescription == 'None':
                    output+='<span style="color: #dc3545; font-weight: bold;">Pending</span>'
                else:
                    output+='<a href="DownloadReport?file='+fname+'" style="background: #28a745; color: white; padding: 6px 12px; border-radius: 4px; text-decoration: none; font-size: 12px;">Download</a>'
                output+='</td></tr>'
        output += "</table></div>"
        context= {'data':output}        
        return render(request,'PatientScreen.html', context)      

def AppointmentAction(request):
    if request.method == 'POST':
        global username, web3, prescriptionList
        doctor = request.POST.get('t1', False)
        patient = request.POST.get('t2', False)
        disease = request.POST.get('t3', False)
        today = str(datetime.now())
        filename = request.FILES['t4'].name
        myfile = request.FILES['t4'].read()
        if os.path.exists("HealthcareApp/static/files/"+filename):
            os.remove("HealthcareApp/static/files/"+filename)
        key = computeQuantumKeys(myfile)
        iv, ciphertext = quantumEncryptMessage(myfile, key, "HealthcareApp/static/files/"+filename)
        # Persist key separately (not stored in the file)
        _store_key(filename, key)
        # Send decryption key to the doctor via email
        doctor_email = _get_user_email(doctor)
        _send_key_email(doctor_email, 'Doctor', filename, key.hex(), 'Patient', patient)
        msg = contract.functions.saveEhr(patient, doctor, disease, filename, 'None', today).transact()
        tx_receipt = web3.eth.waitForTransactionReceipt(msg)
        prescriptionList.append([patient, doctor, disease, filename, 'None', today])

        # Prepare transaction details for display
        context = {
            'message': f'Appointment Confirmed with Dr. {doctor}<br/>Appointment ID: {len(prescriptionList)}',
            'tx_hash': tx_receipt['transactionHash'].hex(),
            'block_number': tx_receipt['blockNumber'],
            'contract_address': tx_receipt['to'],
            'from_account': tx_receipt['from'],
            'gas_used': tx_receipt['gasUsed'],
            'status': 'Success' if tx_receipt['status'] == 1 else 'Failed',
            'back_url': '/BookAppointment',
            'enc_key': key.hex(),
            'enc_filename': filename,
        }
        return render(request, 'TransactionDetails.html', context)        

def Appointment(request):
    if request.method == 'GET':
        global username
        doctor = request.GET['doctor']
        today = datetime.now()
        month = today.month
        year = today.year
        day = today.day
        output = '<tr><td><font size="3" color="black">Doctor&nbsp;Name</td><td><input type="text" name="t1" size="25" value="'+doctor+'" readonly/></td></tr>'
        output += '<tr><td><font size="3" color="black">Patient&nbsp;Name</td><td><input type="text" name="t2" size="25" value="'+username+'" readonly/></td></tr>'
        output += '<tr><td><font size="3" color="black">Disease&nbsp;Details</td><td><input type="text" name="t3" size="40" /></td></tr>'
        output += '<tr><td><font size="3" color="black">Upload&nbsp;Medical&nbsp;Report</td><td><input type="file" name="t4" size="40" /></td></tr>'
        context= {'data':output}
        return render(request,'BookAppointment.html', context)      

def BookAppointment(request):
    if request.method == 'GET':
        global usersList
        output = '<div style="background: #f8f9fa; padding: 20px; border-radius: 10px; margin: 20px auto; max-width: 95%; overflow-x: auto;">'
        output += '<table style="width: 100%; border-collapse: collapse; background: white; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">'
        output+='<tr style="background: #17a2b8; color: white;">'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Doctor Name</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Phone</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Email</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Address</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px;">Specialization</th>'
        output+='<th style="padding: 12px; border: 1px solid #ddd; font-size: 14px; white-space: nowrap; min-width: 110px;">Book</th></tr>'
        for i in range(len(usersList)):
            ul = usersList[i]
            if ul[6] == 'Doctor':
                output+='<tr style="background: #ffffff;">'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000; font-weight: bold;">'+ul[0]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+ul[2]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+ul[3]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+ul[4]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; color: #000;">'+ul[5]+'</td>'
                output+='<td style="padding: 10px; border: 1px solid #ddd; text-align: center; white-space: nowrap; min-width: 110px;">'
                output+='<a href="Appointment?doctor='+ul[0]+'" style="background: #28a745; color: white; padding: 8px 16px; border-radius: 4px; text-decoration: none; font-size: 13px; font-weight: bold; white-space: nowrap; display: inline-block;">Book Now</a>'
                output+='</td></tr>'
        output += "</table></div>"
        context= {'data':output}        
        return render(request,'PatientScreen.html', context)      

def BlockchainInfo(request):
    if request.method == 'GET':
        global contract, web3, usersList, prescriptionList
        
        # Get blockchain information
        contract_address = '0xC66dDdA93d717D30B300bBb1E13838aB473b22b1'
        network = 'http://127.0.0.1:9545'
        network_id = web3.net.version
        
        # Get accounts
        accounts = web3.eth.accounts
        accounts_html = '<table border="1" style="width:100%; border-collapse: collapse;">'
        accounts_html += '<tr style="background: #3498db; color: white;"><th>Index</th><th>Account Address</th></tr>'
        for i, account in enumerate(accounts):
            accounts_html += f'<tr><td style="padding: 8px; text-align: center;">{i}</td><td style="padding: 8px; font-family: monospace; font-size: 12px;">{account}</td></tr>'
        accounts_html += '</table>'
        
        context = {
            'contract_address': contract_address,
            'network': network,
            'network_id': network_id,
            'accounts_html': accounts_html,
            'total_users': len(usersList),
            'total_appointments': len(prescriptionList)
        }
        return render(request, 'BlockchainInfo.html', context)

def ReloadBlockchain(request):
    if request.method == 'GET':
        getUsersList()
        getPrescriptionList()
        context = {'data': 'Blockchain data reloaded successfully!'}
        return render(request, 'index.html', context)

def index(request):
    if request.method == 'GET':
        return render(request,'index.html', {})

def Register(request):
    if request.method == 'GET':
       return render(request, 'Register.html', {})
    
def DoctorLogin(request):
    if request.method == 'GET':
       return render(request, 'DoctorLogin.html', {})

def PatientLogin(request):
    if request.method == 'GET':
       return render(request, 'PatientLogin.html', {})

def isUserExists(username):
    is_user_exists = False
    global details
    mysqlConnect = pymysql.connect(host='127.0.0.1',port = 3306,user = 'root', password = 'root', database = 'doctorpatientapp',charset='utf8')
    with mysqlConnect:
        result = mysqlConnect.cursor()
        result.execute("select * from user_signup where username='"+username+"'")
        lists = result.fetchall()
        for ls in lists:
            is_user_exists = True
    return is_user_exists    

def RegisterAction(request):
    if request.method == 'POST':
        global usersList, web3
        username = request.POST.get('t1', False)
        password = request.POST.get('t2', False)
        contact = request.POST.get('t3', False)
        email = request.POST.get('t4', False)
        address = request.POST.get('t5', False)
        desc = request.POST.get('t6', False)
        usertype = request.POST.get('t7', False)
        
        try:
            count = contract.functions.getUserCount().call()
            status = "none"
            for i in range(0, count):
                user1 = contract.functions.getUsername(i).call()
                if username == user1:
                    status = "exists"
                    break
            if status == "none":
                msg = contract.functions.saveUser(username, password, contact, email, address, desc, usertype).transact()
                tx_receipt = web3.eth.waitForTransactionReceipt(msg)
                usersList.append([username, password, contact, email, address, desc, usertype])
                
                # Prepare transaction details for display
                back_url = '/DoctorLogin.html' if usertype == 'Doctor' else '/PatientLogin.html'
                context = {
                    'message': f'Registration Successful for {username} as {usertype}',
                    'tx_hash': tx_receipt['transactionHash'].hex(),
                    'block_number': tx_receipt['blockNumber'],
                    'contract_address': tx_receipt['to'],
                    'from_account': tx_receipt['from'],
                    'gas_used': tx_receipt['gasUsed'],
                    'status': 'Success' if tx_receipt['status'] == 1 else 'Failed',
                    'back_url': back_url
                }
                return render(request, 'TransactionDetails.html', context)
            else:
                context= {'data':'Given username already exists'}
                return render(request, 'Register.html', context)
        except Exception as e:
            context= {'data':f'Blockchain Error: Make sure Truffle blockchain is running at http://127.0.0.1:9545 and contract is deployed. Error: {str(e)}'}
            return render(request, 'Register.html', context)

def PatientLoginAction(request):
    if request.method == 'POST':
        global username, contract, usersList
        username = request.POST.get('t1', False)
        password = request.POST.get('t2', False)
        status = 'none'
        for i in range(len(usersList)):
            ulist = usersList[i]
            user1 = ulist[0]
            pass1 = ulist[1]
            utype = ulist[6]
            if user1 == username and pass1 == password and utype == "Patient":
                status = "success"
                break
        if status == 'success':
            output = 'Welcome '+username
            context= {'data':output}
            return render(request, "PatientScreen.html", context)
        if status == 'none':
            context= {'data':'Invalid login details'}
            return render(request, 'PatientLogin.html', context)
        
def DoctorLoginAction(request):
    if request.method == 'POST':
        global username, contract, usersList
        username = request.POST.get('t1', False)
        password = request.POST.get('t2', False)
        status = 'none'
        for i in range(len(usersList)):
            ulist = usersList[i]
            user1 = ulist[0]
            pass1 = ulist[1]
            utype = ulist[6]
            if user1 == username and pass1 == password and utype == "Doctor":
                status = "success"
                break
        if status == 'success':
            output = 'Welcome '+username
            context= {'data':output}
            return render(request, "DoctorScreen.html", context)
        if status == 'none':
            context= {'data':'Invalid login details'}
            return render(request, 'DoctorLogin.html', context)