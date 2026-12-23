// src/App.tsx

import Navbar from './components/layout/Navbar'
import Footer from './components/layout/Footer'
import About from './pages/About'
import Home from './pages/Home'

import { isAbout } from './navigation'

function App() {
  return (
    <>
      <Navbar />
      {isAbout ? <About /> : <Home />}
      <Footer />
    </>
  )
}

export default App