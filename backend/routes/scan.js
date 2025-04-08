const express = require('express');
const { exec } = require('child_process'); // To run the nmap command
const router = express.Router();

router.get('/scan', (req, res) => {
    const target = req.query.target;
    exec(`python path_to_your_script/nmap_scan.py ${target}`, (error, stdout, stderr) => {
        if (error) {
            return res.status(500).json({ error: stderr });
        }
        res.json(JSON.parse(stdout));
    });
});

module.exports = router;
