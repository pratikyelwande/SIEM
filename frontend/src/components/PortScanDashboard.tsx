import { useState } from 'react';
import { Link } from 'react-router-dom';

const PortScanDashboard = () => {
  const [target, setTarget] = useState('');
  const [scanType, setScanType] = useState('syn_scan');
  const [portRange, setPortRange] = useState('1-65535');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleScan = async () => {
    setLoading(true);
    setError('');
    try {
      const response = await fetch(`http://localhost:3000/api/scan?target=${target}&type=${scanType}&ports=${portRange}`);
      const data = await response.json();
      setResults(data);
    } catch (err) {
        console.log(err);
      setError('Error scanning target');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col min-h-screen bg-gray-900 text-white">
      {/* Navbar */}
      <nav className="bg-gray-800 p-4">
        <div className="container mx-auto flex justify-between items-center">
          <div className="text-2xl font-bold">
            <Link to="/home">SEIM</Link>
          </div>
          <div>
            <Link to="/home" className="mx-4 hover:text-cyan-400">Home</Link>
            <Link to="/about-us" className="mx-4 hover:text-cyan-400">About Us</Link>
            <Link to="/our-team" className="mx-4 hover:text-cyan-400">Our Team</Link>
            <Link to="/port-scan" className="mx-4 hover:text-cyan-400">Port Scan Dashboard</Link>
          </div>
        </div>
      </nav>

      <div className="p-6">
        <h2 className="text-3xl font-bold mb-4">Port Scan Dashboard</h2>
        <p className="mb-6">Identify open ports and assess potential vulnerabilities.</p>
        
        <div className="mb-4">
          <label className="block mb-2">Target IP or Domain:</label>
          <input
            type="text"
            placeholder="Enter target IP or domain"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            className="flex-grow p-2 border border-gray-700 rounded focus:outline-none focus:ring-2 focus:ring-cyan-500"
          />
        </div>

        <div className="mb-4">
          <label className="block mb-2">Scan Type:</label>
          <select
            value={scanType}
            onChange={(e) => setScanType(e.target.value)}
            className="border p-2 mr-4 rounded bg-gray-800 text-white focus:outline-none focus:ring-2 focus:ring-cyan-500"
          >
            <option value="syn_scan">SYN Scan</option>
            <option value="tcp_connect">TCP Connect Scan</option>
            <option value="udp_scan">UDP Scan</option>
            <option value="full_scan">Full Scan</option>
            {/* Add more scan types as needed */}
          </select>
        </div>

        <div className="mb-4">
          <label className="block mb-2">Port Range:</label>
          <input
            type="text"
            placeholder="Enter port range (e.g., 1-1024)"
            value={portRange}
            onChange={(e) => setPortRange(e.target.value)}
            className="border p-2 rounded"
          />
        </div>

        <button
          onClick={handleScan}
          className="bg-cyan-500 text-white p-2 rounded hover:bg-cyan-600 transition duration-200"
        >
          Start Scan
        </button>

        {loading && <p className="mt-4">Loading...</p>}
        {error && <p className="mt-4 text-red-500">{error}</p>}
        
        {results.length > 0 && (
          <div className="mt-6">
            <h3 className="text-xl font-semibold">Scan Results:</h3>
            <table className="min-w-full mt-2 border border-gray-700">
              <thead>
                <tr className="bg-gray-800">
                  <th className="border border-gray-600 p-2">Port</th>
                  <th className="border border-gray-600 p-2">Protocol</th>
                  <th className="border border-gray-600 p-2">State</th>
                  <th className="border border-gray-600 p-2">Service</th>
                  <th className="border border-gray-600 p-2">Version</th>
                </tr>
              </thead>
              <tbody>
                {results.map((result, index) => (
                  <tr key={index} className="bg-gray-700">
                    <td className="border border-gray-600 p-2">{result.port}</td>
                    <td className="border border-gray-600 p-2">{result.protocol}</td>
                    <td className="border border-gray-600 p-2">{result.state}</td>
                    <td className="border border-gray-600 p-2">{result.service}</td>
                    <td className="border border-gray-600 p-2">{result.version}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default PortScanDashboard;
