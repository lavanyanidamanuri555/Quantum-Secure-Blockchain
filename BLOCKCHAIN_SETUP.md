# Blockchain Setup Instructions

## Prerequisites
1. Make sure Truffle is installed: `npm install -g truffle`
2. Navigate to the hello-eth directory

## Steps to Run:

### 1. Start Truffle Blockchain
Open a terminal and run:
```
cd hello-eth
truffle develop
```

This will start the blockchain at http://127.0.0.1:9545 and show 10 accounts.

### 2. Deploy Smart Contract
Inside the truffle console, run:
```
migrate --reset
```

### 3. Update Contract Address
After migration, copy the contract address from the output (look for "contract address: 0x...")
Update this address in `HealthcareApp/views.py` line 29:
```python
deployed_contract_address = '0xYOUR_NEW_CONTRACT_ADDRESS'
```

### 4. Start Django Server
In another terminal:
```
cd Quantum
py manage.py runserver
```

### 5. Access Application
Open browser: http://127.0.0.1:8000

## Important Notes:
- Keep the Truffle console running while using the application
- If you restart Truffle, you must redeploy the contract and update the address
- The blockchain data is temporary and resets when Truffle is restarted
