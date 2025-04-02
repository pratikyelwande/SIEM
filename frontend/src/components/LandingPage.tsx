import { Link } from "react-router-dom";

const LandingPage = () => {
  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-gray-900 text-white">
      {/* Hero Section */}
      <section className="text-center py-20">
        <h1 className="text-4xl font-bold text-align-center mb-4 text-shadow-fuchsia-400">SEIM</h1>
        <h2 className="text-2xl font-medium text-cyan-400"> Security Information and Event Management</h2>
        <h1 className="text-4xl font-bold mb-4">
          Powerful Security & Compliance
        </h1>
        <p className="text-lg text-gray-300 mb-6">
          The leading vulnerability assessment tool for professionals.
        </p>
        <Link to="/signup">
          <button className="bg-blue-500 hover:bg-blue-600 px-6 py-3 rounded-lg text-white font-semibold transition">
            Get Started
          </button>
        </Link>
      </section>

      {/* Features Section */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-8 max-w-4xl py-10">
        <div className="bg-gray-800 p-6 rounded-lg text-center">
          <h2 className="text-xl font-semibold">Vulnerability Detection</h2>
          <p className="text-gray-400 mt-2">
            Identify security risks with advanced scanning.
          </p>
        </div>
        <div className="bg-gray-800 p-6 rounded-lg text-center">
          <h2 className="text-xl font-semibold">Automated Compliance</h2>
          <p className="text-gray-400 mt-2">
            Meet industry standards with ease.
          </p>
        </div>
        <div className="bg-gray-800 p-6 rounded-lg text-center">
          <h2 className="text-xl font-semibold">Real-time Reporting</h2>
          <p className="text-gray-400 mt-2">
            Get insights into your security posture instantly.
          </p>
        </div>
      </section>

      {/* About Section */}
      <section className="max-w-3xl text-center py-10">
        <h2 className="text-2xl font-semibold">About Our Platform</h2>
        <p className="text-gray-400 mt-4">
          We provide cutting-edge vulnerability assessment tools to protect
          organizations from cyber threats. Built for security professionals.
        </p>
      </section>

      {/* Footer */}
      <footer className="w-full py-6 bg-gray-800 text-center">
        <p className="text-gray-400">
          © 2025 Security Pro. All Rights Reserved.
        </p>
      </footer>
    </div>
  );
};

export default LandingPage;
