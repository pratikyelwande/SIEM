const { exec } = require('child_process');

exports.scan = (req, res) => {
    const { target, type, ports } = req.query;
    exec(`python path_to_your_script/nmap_scan.py ${target} --type ${type} --ports ${ports}`, (error, stdout, stderr) => {
        if (error) {
            return res.status(500).json({ error: stderr });
        }
        res.json(JSON.parse(stdout));
    });
};
