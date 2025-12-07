const si = require('systeminformation');

exports.getNetworkInfo = async (req, res) => {
    try {
        // Get basic system OS info
        const osInfo = await si.osInfo();

        // Get network interfaces info
        const networks = await si.networkInterfaces();

        if (!networks || networks.length === 0) {
            return res.status(404).json({
                error: 'No network interfaces found'
            });
        }

        // Try to find first active, non-internal, private IP interface
        const activeInterface = networks.find(intf =>
            intf.operstate === 'up' &&
            !intf.internal &&
            intf.ip4 &&
            /^(10\.|172\.(1[6-9]|2[0-9]|3[0-1])|192\.168)/.test(intf.ip4)
        );

        // If no active private IP interface, fallback to first non-internal interface
        const targetInterface = activeInterface || networks.find(intf => !intf.internal) || networks[0];

        const result = {
            os: normalizePlatform(osInfo.platform),
            mac_address: targetInterface?.mac || 'Not Found',
            private_ip: targetInterface?.ip4 || 'Not Found'
        };

        res.status(200).json(result);

    } catch (error) {
        console.error('Error fetching network info:', error);
        res.status(500).json({
            error: 'Failed to retrieve network information',
            details: error.message
        });
    }
};

// Helper function to normalize OS names
function normalizePlatform(platform) {
    switch (platform) {
        case 'darwin':
            return 'macos';
        case 'win32':
            return 'windows';
        case 'linux':
            return 'linux';
        default:
            return platform;
    }
}
