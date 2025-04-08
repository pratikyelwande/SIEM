import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Loader from './Loader';

const HomePage = () => {
  const [ipAddress, setIpAddress] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Fetch the IP address from an external API
    const fetchIpAddress = async () => {
      try {
        const response = await fetch('https://api.ipify.org?format=json');
        const data = await response.json();
        setIpAddress(data.ip);
      } catch (error) {
        console.error('Error fetching IP address:', error);
      }
    };

    fetchIpAddress();
    const timer = setTimeout(() => {
      setLoading(false);
    }, 2000);
    return () => clearTimeout(timer);

  }, []);

  if (loading) {
    return <Loader />;
  }


  return (
    <div className="flex flex-col min-h-screen bg-gray-900 text-white">
      {/* Navbar */}
      <nav className="bg-gray-800 p-4">
        <div className="container mx-auto flex justify-between items-center">
          <div className="text-2xl font-bold">
            <Link to="/home">SEIM</Link> {/* Logo */}
          </div>
          <div>
            <Link to="/home" className="mx-4 hover:text-cyan-400">Home</Link>
            <Link to="/about-us" className="mx-4 hover:text-cyan-400">About Us</Link>
            <Link to="/our-team" className="mx-4 hover:text-cyan-400">Our Team</Link>
            <Link to="/port-scan" className="mx-4 hover:text-cyan-400">Port Scan Dashboard</Link>
          </div>
        </div>
      </nav>

      {/* Main Content */}
      <main className="flex-grow flex flex-col items-center justify-center text-center py-20">
        <h1 className="text-5xl font-bold mb-4">Welcome to SEIM</h1>

        <p className="mb-4">
          Your current IP address: <strong>{ipAddress || 'Loading...'}</strong>
        </p>
      </main>

      {/* Footer */}
      <footer className="bg-gray-800 text-center py-6">
        <p className="text-gray-400">© 2025 Security Pro. All Rights Reserved.</p>
      </footer>
    </div>
  );
};

export default HomePage;
