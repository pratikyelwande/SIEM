const { exec } = require('child_process');
const os = require('os');
const axios = require('axios');
require('dotenv').config();

const GO_SERVER_PORT = process.env.GO_SERVER_PORT;

const changeMacAddress = async (req, res) => {
    const { selectedInterface } = req.body;

    try {
        const currentOS = os.platform();
        let response;

        if (!selectedInterface) {
            return res.status(400).json({ error: 'No interface specified' });
        }

        if (currentOS === 'linux') {
            const interfaces = await getNetworkInterfaces();
            if (!interfaces.includes(selectedInterface)) {
                return res.status(400).json({ error: 'Invalid network interface' });
            }

            response = await axios.post(`${GO_SERVER_PORT}/mac-changer`, {
                selectedInterface
            });
        } else if (currentOS === 'win32') {
            // Send to Go server — Go handles a response saying unsupported for Windows
            response = await axios.post(`${GO_SERVER_PORT}/mac-changer`, {
                selectedInterface
            });
        } else {
            return res.status(400).json({ error: 'Unsupported OS' });
        }

        return res.json(response.data);
    } catch (error) {
        console.error('MAC change error:', error.response?.data || error.message);
        return res.status(500).json({
            error: 'MAC address change failed',
            details: error.response?.data || error.message
        });
    }
};

const getNetworkInterfaces = () => {
    return new Promise((resolve, reject) => {
        exec('ls /sys/class/net', (err, stdout) => {
            if (err) reject(err);
            resolve(stdout.trim().split('\n'));
        });
    });
};

module.exports = { changeMacAddress };
