import { BrowserRouter, Routes, Route } from "react-router-dom";
import "./App.css";
import HomePage from "./components/HomePage";
import LandingPage from "./components/LandingPage";
import Signup from "./components/Signup"; // Import Signup
import Login from "./components/Login"; // Import Login

function App() {
    return (
        <BrowserRouter>
            <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/home" element={<HomePage />} />
                <Route path="/signup" element={<Signup />} /> {/* Signup Route */}
                <Route path="/login" element={<Login />} /> {/* Login Route */}
            </Routes>
        </BrowserRouter>
    );
}

export default App;
