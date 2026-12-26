// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
}

/// @notice Pays the wallets in the Merkle tree that the scanner exports. Not audited. Try it on a testnet first.
/// The tree is fixed for `delay` seconds before anyone can claim, so a wallet that was left out can still appeal and the owner can
/// still replace the tree. Once claiming is open, the tree can never change.
contract ReviewedClaim {
    IERC20 public immutable token;
    address public immutable owner;
    uint256 public immutable delay;
    uint256 public immutable claimPeriod;
    bytes32 public root;
    uint256 public opensAt;
    mapping(address => bool) public claimed;

    event RootSet(bytes32 root, uint256 opensAt);
    event Claimed(address indexed wallet, uint256 amount);

    error NotOwner();
    error AlreadyOpen();
    error NotOpen();
    error AlreadyClaimed();
    error BadProof();
    error StillOpen();
    error TransferFailed();

    constructor(IERC20 token_, uint256 delay_, uint256 claimPeriod_) {
        token = token_;
        owner = msg.sender;
        delay = delay_;
        claimPeriod = claimPeriod_;
    }

    function setRoot(bytes32 root_) external {
        if (msg.sender != owner) revert NotOwner();
        if (opensAt != 0 && block.timestamp >= opensAt) revert AlreadyOpen();
        root = root_;
        opensAt = block.timestamp + delay;
        emit RootSet(root_, opensAt);
    }

    /// @dev Anyone may send the transaction, but the tokens always go to `wallet`.
    function claim(address wallet, uint256 amount, bytes32[] calldata proof) external {
        if (opensAt == 0 || block.timestamp < opensAt || block.timestamp >= opensAt + claimPeriod) revert NotOpen();
        if (claimed[wallet]) revert AlreadyClaimed();
        bytes32 node = keccak256(bytes.concat(keccak256(abi.encode(wallet, amount))));
        for (uint256 i; i < proof.length; ++i) {
            bytes32 p = proof[i];
            node = node < p ? keccak256(abi.encodePacked(node, p)) : keccak256(abi.encodePacked(p, node));
        }
        if (node != root) revert BadProof();
        claimed[wallet] = true;
        _send(wallet, amount);
        emit Claimed(wallet, amount);
    }

    /// @notice Returns what nobody claimed, after the claim period.
    function sweep(uint256 amount) external {
        if (msg.sender != owner) revert NotOwner();
        if (opensAt == 0 || block.timestamp < opensAt + claimPeriod) revert StillOpen();
        _send(owner, amount);
    }

    function _send(address to, uint256 amount) private {
        (bool ok, bytes memory data) = address(token).call(abi.encodeCall(IERC20.transfer, (to, amount)));
        if (!ok || (data.length != 0 && !abi.decode(data, (bool))) || address(token).code.length == 0) revert TransferFailed();
    }
}
