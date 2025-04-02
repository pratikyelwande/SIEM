import styled from "styled-components";

const Loader = () => {
  return (
    <StyledWrapper>
      <div id="container">
        <span className="loading-circle sp1">
          <span className="loading-circle sp2">
            <span className="loading-circle sp3" />
          </span>
        </span>
      </div>
    </StyledWrapper>
  );
};

const StyledWrapper = styled.div`
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100vh;
  background-color: #101828;

  #container {
    width: 100px;
    height: 125px;
  }

  .loading-title {
    display: block;
    text-align: center;
    font-size: 20px;
    font-family: "Inter", sans-serif;
    font-weight: bold;
    padding-bottom: 15px;
    color: #888;
  }

  .loading-circle {
    display: block;
    border-left: 5px solid;
    border-top-left-radius: 100%;
    border-top: 5px solid;
    margin: 5px;
    animation-name: Loader_611;
    animation-duration: 1500ms;
    animation-timing-function: linear;
    animation-delay: 0s;
    animation-iteration-count: infinite;
    animation-direction: normal;
    animation-fill-mode: forwards;
  }

  .sp1 {
    border-left-color: #f44336;
    border-top-color: #f44336;
    width: 40px;
    height: 40px;
  }

  .sp2 {
    border-left-color: #ffc107;
    border-top-color: #ffc107;
    width: 30px;
    height: 30px;
  }

  .sp3 {
    width: 20px;
    height: 20px;
    border-left-color: #8bc34a;
    border-top-color: #8bc34a;
  }

  @keyframes Loader_611 {
    0% {
      transform: rotate(0deg);
      transform-origin: right bottom;
    }
    25% {
      transform: rotate(90deg);
      transform-origin: right bottom;
    }
    50% {
      transform: rotate(180deg);
      transform-origin: right bottom;
    }
    75% {
      transform: rotate(270deg);
      transform-origin: right bottom;
    }
    100% {
      transform: rotate(360deg);
      transform-origin: right bottom;
    }
  }
`;

export default Loader;